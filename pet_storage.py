"""Versioned collection storage with validated backup recovery.

Legacy files are never written. Unknown future schemas are never downgraded.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
from uuid import uuid4
from persistence import decode_save, log
from pet import Pet, WEBBY_ID, WEBBY_ORIGIN
from eggs import validate_incubation, EGG_SCHEMA_VERSION
from metamorphosis import FutureLifecycleError

SCHEMA_VERSION = 1

class FutureSchemaError(ValueError):
    pass

def validate_collection(data):
    if not isinstance(data,dict) or type(data.get('schema_version')) is not int:
        raise ValueError('Missing collection schema version')
    if data['schema_version'] > SCHEMA_VERSION:
        raise FutureSchemaError('Collection requires a newer DeskBug version')
    if data['schema_version'] != SCHEMA_VERSION or not isinstance(data.get('pets'),list):
        raise ValueError('Unsupported or invalid collection schema')
    try:
        pets = [Pet.from_record(record) for record in data['pets']]
    except FutureLifecycleError as error:
        raise FutureSchemaError(str(error)) from error
    identifiers = [pet.id for pet in pets]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError('Duplicate pet IDs')
    webbies = [pet for pet in pets if pet.origin == WEBBY_ORIGIN]
    if len(webbies) != 1 or webbies[0].id != WEBBY_ID or webbies[0].species != 'spider':
        raise ValueError('Collection must contain exactly one default Webby')
    if data.get('default_pet_id') != WEBBY_ID or data.get('selected_pet_id') not in identifiers:
        raise ValueError('Invalid default or selected pet')
    if 'incubation' in data:
        nursery=data['incubation']
        if not isinstance(nursery,dict) or type(nursery.get('schema_version')) is not int:
            raise ValueError('Invalid incubation schema')
        # Higher nested schemas remain opaque/preserved, so older versions can
        # keep Webby running without downgrading newer egg data.
        if nursery['schema_version'] <= EGG_SCHEMA_VERSION:
            validate_incubation(nursery,pets)
    return deepcopy(data)


def atomic_collection_write(path, payload):
    temporary = None
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='wb',dir=path.parent,prefix=path.name+'.',suffix='.tmp',delete=False) as file:
            temporary=Path(file.name)
            file.write(payload);file.flush();os.fsync(file.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

class PetCollectionStore:
    def __init__(self,path):
        self.path=Path(path)
        self.backup_path=self.path.with_suffix('.json.bak')
        self.read_only=False
        self.status='new'
        self._preserved_payloads={}

    def _read(self,path):
        return validate_collection(decode_save(path.read_text(encoding='utf-8')))

    def load(self):
        try:
            data=self._read(self.path)
            self.status='loaded'
            return data
        except FutureSchemaError:
            self.status='future-schema';self.read_only=True
            log.warning('Pet collection uses a future schema; saving disabled')
            return None
        except (OSError,ValueError,TypeError):
            pass
        try:
            data=self._read(self.backup_path)
            self.status='recovered-backup'
            log.warning('Using validated pet collection backup')
            return data
        except FutureSchemaError:
            self.status='future-schema';self.read_only=True
            return None
        except (OSError,ValueError,TypeError):
            self.status='legacy-fallback'
            if self.path.exists() or self.backup_path.exists():
                log.warning('No valid collection remains; rebuilding from untouched legacy saves')
            return None

    def _preserve_corrupt(self,path,payload):
        if self._preserved_payloads.get(path) == payload:
            return
        archive=path.with_name(path.name+'.corrupt-'+str(uuid4()))
        with archive.open('xb') as file:
            file.write(payload);file.flush();os.fsync(file.fileno())
        self._preserved_payloads[path]=payload

    def save(self,data):
        if self.read_only:
            return False
        try:
            validate_collection(data)
            payload=json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')
            try:
                current=self.path.read_bytes()
            except FileNotFoundError:
                current=None
            if current == payload:
                # Multiple callers may save the same tick (sleep/UI/shutdown).
                # Retain the previous distinct valid backup and avoid disk I/O.
                self.status='saved'
                return True
            if current is not None:
                try:
                    validate_collection(decode_save(current.decode('utf-8')))
                except FutureSchemaError:
                    self.read_only=True;self.status='future-schema'
                    return False
                except (ValueError,TypeError):
                    self._preserve_corrupt(self.path,current)
                else:
                    try:
                        old_backup=self.backup_path.read_bytes()
                    except FileNotFoundError:
                        old_backup=None
                    if old_backup is not None:
                        try:
                            validate_collection(decode_save(old_backup.decode('utf-8')))
                        except FutureSchemaError:
                            self.read_only=True;self.status='future-schema'
                            return False
                        except (ValueError,TypeError):
                            self._preserve_corrupt(self.backup_path,old_backup)
                    atomic_collection_write(self.backup_path,current)
            atomic_collection_write(self.path,payload)
            self.status='saved'
            return True
        except (OSError,ValueError,TypeError):
            log.exception('Pet collection save failed; existing files retained')
            return False
