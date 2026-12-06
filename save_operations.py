"""Verified save snapshots and recoverable two-file new-game transactions.

Only DeskBug's managed collection is replaced. Legacy saves and preferences
are backed up but never changed. No application widgets or live desktop APIs.
"""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from uuid import uuid4
from persistence import decode_save
from pet import Pet, WEBBY_ID, WEBBY_ORIGIN
from pet_storage import atomic_collection_write, validate_collection, SCHEMA_VERSION

JOURNAL='reset_transaction.json'
BASELINE='game_baseline.json'
MANIFEST='manifest.json'
LIVE='live-state.json'
SAVE_NAMES={BASELINE,'pets.json','pets.json.bak','pet_data.json','progress.json','home.json','pet.json','settings.json','eggs.json','eggs.json.bak'}


def fresh_collection():
    pet=Pet(WEBBY_ID,'spider','Webby',origin=WEBBY_ORIGIN)
    return {'schema_version':SCHEMA_VERSION,'default_pet_id':WEBBY_ID,'selected_pet_id':WEBBY_ID,
            'pets':[pet.to_record()],'incubation':{'schema_version':1,'starter_claimed':False,'eggs':[]}}


def encode(data):
    return json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')


def allowed_name(name):
    return isinstance(name,str) and Path(name).name==name and '/' not in name and '\\' not in name and (
        name in SAVE_NAMES or name==LIVE or name.startswith(('pets.json.corrupt-','pets.json.bak.corrupt-')))


def validate_backup(folder):
    folder=Path(folder)
    manifest=decode_save((folder/MANIFEST).read_text(encoding='utf-8'))
    if manifest.get('schema_version')!=1 or not isinstance(manifest.get('files'),dict) or LIVE not in manifest['files']:
        raise ValueError('Invalid backup manifest')
    for name,record in manifest['files'].items():
        if not allowed_name(name) or not isinstance(record,dict):raise ValueError('Unsafe backup entry')
        path=folder/name
        if path.is_symlink():raise ValueError('Backup symlinks are not supported')
        payload=path.read_bytes()
        if record.get('size')!=len(payload) or record.get('sha256')!=hashlib.sha256(payload).hexdigest():
            raise ValueError('Backup checksum mismatch')
    state=validate_collection(decode_save((folder/LIVE).read_text(encoding='utf-8')))
    return manifest,state


def create_backup(manager,reason):
    state=validate_collection(manager._payload())
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder=manager.directory/'backups'/(stamp+'-'+str(uuid4()))
    folder.mkdir(parents=True,exist_ok=False)
    payloads={LIVE:encode(state)}
    for path in manager.directory.iterdir():
        if allowed_name(path.name) and path.name!=LIVE:
            if path.is_symlink():raise ValueError('Save symlinks are not supported')
            payloads[path.name]=path.read_bytes()
    manifest={'schema_version':1,'created_at':datetime.now(timezone.utc).isoformat(),'reason':reason,'files':{}}
    for name,payload in payloads.items():
        atomic_collection_write(folder/name,payload)
        manifest['files'][name]={'size':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}
    atomic_collection_write(folder/MANIFEST,encode(manifest))
    validate_backup(folder)  # Read every copied byte back before touching active saves.
    return folder


def _journal_backup(directory,record):
    name=record.get('backup')
    if not isinstance(name,str) or Path(name).name!=name or '/' in name or '\\' in name:
        raise ValueError('Invalid reset recovery path')
    folder=directory/'backups'/name
    if folder.is_symlink():raise ValueError('Reset recovery symlinks are not supported')
    return folder


def recover_pending_reset(directory):
    directory=Path(directory);path=directory/JOURNAL
    try:record=decode_save(path.read_text(encoding='utf-8'))
    except FileNotFoundError:return
    if record.get('schema_version')!=1 or record.get('phase') not in ('prepared','committed'):
        raise ValueError('Invalid reset recovery journal; active saves were not changed')
    folder=_journal_backup(directory,record)
    manifest,state=validate_backup(folder)
    if record['phase']=='prepared':
        # Restore the live pre-operation state (including unsaved in-memory XP).
        payload=encode(state)
        atomic_collection_write(directory/BASELINE,payload)
        atomic_collection_write(directory/'pets.json.bak',payload)
        atomic_collection_write(directory/'pets.json',payload)
    path.unlink()  # Our own journal only. No legacy file is removed.


class SaveOperations:
    def __init__(self,manager):self.manager=manager

    def new_game(self, *, confirmed=False):
        return self._replace(fresh_collection(),confirmed,'new-game')

    def restore(self,folder, *, confirmed=False):
        _,state=validate_backup(folder)
        return self._replace(state,confirmed,'restore')

    def _replace(self,state,confirmed,reason):
        if confirmed is not True:raise PermissionError('Explicit confirmation required')
        manager=self.manager
        if getattr(manager,'reset_in_progress',False):raise RuntimeError('A reset is already running')
        if manager.store.read_only:raise OSError('Read-only collection cannot be reset')
        state=validate_collection(state)
        manager.reset_in_progress=True
        journal=manager.directory/JOURNAL
        try:
            if journal.exists():raise OSError('Pending recovery must complete before another reset')
            backup=create_backup(manager,reason)
            record={'schema_version':1,'phase':'prepared','backup':backup.name}
            try:
                atomic_collection_write(journal,encode(record))
                payload=encode(state)
                atomic_collection_write(manager.directory/BASELINE,payload)
                atomic_collection_write(manager.directory/'pets.json.bak',payload)
                atomic_collection_write(manager.directory/'pets.json',payload)
                record['phase']='committed'
                atomic_collection_write(journal,encode(record))
            except (Exception,KeyboardInterrupt):
                try:
                    if journal.exists():
                        # Even an uncertain error after the committed marker is
                        # rolled back here; make recovery intent durable first.
                        record['phase']='prepared'
                        atomic_collection_write(journal,encode(record))
                    recover_pending_reset(manager.directory)
                except BaseException:
                    manager.store.read_only=True  # Freeze autosaves until safe recovery on restart.
                raise
            # Both files now represent one fresh/restored state; stale backup
            # recovery cannot accidentally resurrect the previous playthrough.
            manager._apply_collection(deepcopy(state))
            try:journal.unlink()
            except OSError:pass  # Committed marker can be cleaned up safely on next launch.
            return backup
        finally:manager.reset_in_progress=False
