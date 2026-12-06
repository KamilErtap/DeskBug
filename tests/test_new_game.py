"""Reset safety tests never use a real LocalAppData profile."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pet_manager import PetManager
from pet import WEBBY_ID
from persistence import write_json,read_json
from save_operations import SaveOperations,validate_backup,fresh_collection,recover_pending_reset,encode,JOURNAL,LIVE
import save_operations

class ResetSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.directory=Path(self.temp.name)
        for name in ('pet_data.json','progress.json','home.json'):
            write_json(self.directory/name,{'level':10,'xp':17,'home_name':'old home','metadata':'legacy'})
        write_json(self.directory/'settings.json',{'language':'tr','rendering_mode':'overlay','animation_speed':70,'web_visible':False})
        self.manager=PetManager(self.directory)
        now=datetime(2026,12,6,tzinfo=timezone.utc)
        self.manager.nursery.clock=lambda:now
        egg=self.manager.claim_starter_egg()
        self.manager.nursery.clock=lambda:now+timedelta(seconds=120)
        self.cat=self.manager.hatch_egg(egg.id)
        self.manager.select(self.cat.id)
        self.manager.default_pet.evolution_state['specialization']='hunter'
        self.manager.save()
        self.original=self.manager._payload()
        self.legacy={name:(self.directory/name).read_bytes() for name in ('pet_data.json','progress.json','home.json','settings.json')}
    def tearDown(self):self.temp.cleanup()
    def test_reset_requires_explicit_confirmation_and_never_writes_when_cancelled(self):
        before=(self.directory/'pets.json').read_bytes()
        with self.assertRaises(PermissionError):SaveOperations(self.manager).new_game()
        self.assertEqual((self.directory/'pets.json').read_bytes(),before)
        self.assertFalse((self.directory/'backups').exists())
    def test_fresh_values_preferences_legacy_and_backup_completeness(self):
        self.manager.default_pet.xp=123 # Include unsaved live state in recovery snapshot.
        backup=SaveOperations(self.manager).new_game(confirmed=True)
        manifest,state=validate_backup(backup)
        self.assertEqual(state['pets'][0]['xp'],123)
        for name,payload in self.legacy.items():
            self.assertEqual((self.directory/name).read_bytes(),payload)
            self.assertEqual((backup/name).read_bytes(),payload)
            self.assertIn(name,manifest['files'])
        self.assertIn('pets.json',manifest['files']);self.assertIn('pets.json.bak',manifest['files'])
        pet=self.manager.default_pet
        self.assertEqual((pet.id,pet.name,pet.level,pet.xp,pet.hunger,pet.energy,pet.happiness),(WEBBY_ID,'Webby',1,0,15,75,90))
        self.assertEqual(pet.habitat,{})
        self.assertFalse(pet.evolution_state)
        self.assertEqual(len(self.manager.pets),1)
        self.assertFalse(self.manager.nursery.starter_claimed)
        self.assertEqual(self.manager.nursery.eggs,())
        self.assertEqual(read_json(self.directory/'pets.json'),fresh_collection())
        self.assertEqual(read_json(self.directory/'pets.json.bak'),fresh_collection())
        self.assertFalse((self.directory/JOURNAL).exists())
        self.assertFalse(self.manager.reset_in_progress)
    def test_restore_restores_identity_selection_eggs_but_preserves_preferences(self):
        backup=SaveOperations(self.manager).new_game(confirmed=True)
        settings=(self.directory/'settings.json').read_bytes()
        second=SaveOperations(self.manager).restore(backup,confirmed=True)
        self.assertNotEqual(second,backup)
        self.assertEqual(self.manager._payload(),self.original)
        self.assertEqual(self.manager.selected_pet.id,self.cat.id)
        self.assertEqual(self.manager.nursery.eggs[0].linked_pet_id,self.cat.id)
        self.assertEqual((self.directory/'settings.json').read_bytes(),settings)
        self.assertEqual(PetManager(self.directory).selected_pet.id,self.cat.id)
    def test_failed_backup_validation_does_not_touch_active_saves(self):
        before=(self.directory/'pets.json').read_bytes()
        with patch('save_operations.validate_backup',side_effect=ValueError('bad copy')):
            with self.assertRaises(ValueError):SaveOperations(self.manager).new_game(confirmed=True)
        self.assertEqual((self.directory/'pets.json').read_bytes(),before)
        self.assertEqual(self.manager._payload(),self.original)
        self.assertFalse((self.directory/JOURNAL).exists())
    def test_partial_write_failure_rolls_back_and_backup_remains_valid(self):
        actual=save_operations.atomic_collection_write;failed=[False]
        def fail_once(path,payload):
            if path==self.directory/'pets.json' and not failed[0]:
                failed[0]=True;raise PermissionError('locked primary')
            return actual(path,payload)
        with patch('save_operations.atomic_collection_write',side_effect=fail_once):
            with self.assertRaises(PermissionError):SaveOperations(self.manager).new_game(confirmed=True)
        self.assertEqual(PetManager(self.directory)._payload(),self.original)
        self.assertEqual(self.manager._payload(),self.original)
        self.assertFalse((self.directory/JOURNAL).exists())
        validate_backup(next((self.directory/'backups').iterdir()))
    def test_interruption_before_commit_is_recovered_on_startup(self):
        actual=save_operations.atomic_collection_write
        def interrupted(path,payload):
            if path==self.directory/'pets.json':raise SystemExit('power loss')
            return actual(path,payload)
        with patch('save_operations.atomic_collection_write',side_effect=interrupted):
            with self.assertRaises(SystemExit):SaveOperations(self.manager).new_game(confirmed=True)
        self.assertTrue((self.directory/JOURNAL).exists())
        restored=PetManager(self.directory)
        self.assertEqual(restored._payload(),self.original)
        self.assertFalse((self.directory/JOURNAL).exists())
    def test_interruption_after_commit_does_not_resurrect_old_game(self):
        actual=save_operations.atomic_collection_write
        def interrupted(path,payload):
            result=actual(path,payload)
            if path==self.directory/JOURNAL and b'committed' in payload:raise SystemExit('power loss')
            return result
        with patch('save_operations.atomic_collection_write',side_effect=interrupted):
            with self.assertRaises(SystemExit):SaveOperations(self.manager).new_game(confirmed=True)
        restored=PetManager(self.directory)
        self.assertEqual(restored._payload(),fresh_collection())
        self.assertFalse((self.directory/JOURNAL).exists())
    def test_failed_rollback_freezes_autosave_until_recovery(self):
        actual=save_operations.atomic_collection_write
        def broken(path,payload):
            if path in (self.directory/'pets.json',self.directory/'pets.json.bak'):raise OSError('disk unavailable')
            return actual(path,payload)
        with patch('save_operations.atomic_collection_write',side_effect=broken):
            with self.assertRaises(OSError):SaveOperations(self.manager).new_game(confirmed=True)
        self.assertTrue(self.manager.store.read_only)
        self.assertFalse(self.manager.save())
        self.assertTrue((self.directory/JOURNAL).exists())
        self.assertEqual(PetManager(self.directory)._payload(),self.original)
    def test_uncertain_committed_write_rolls_back_in_process(self):
        actual=save_operations.atomic_collection_write;failed=[False]
        def uncertain(path,payload):
            result=actual(path,payload)
            if path==self.directory/JOURNAL and b'committed' in payload and not failed[0]:
                failed[0]=True;raise OSError('uncertain write result')
            return result
        with patch('save_operations.atomic_collection_write',side_effect=uncertain):
            with self.assertRaises(OSError):SaveOperations(self.manager).new_game(confirmed=True)
        self.assertEqual(self.manager._payload(),self.original)
        self.assertEqual(PetManager(self.directory)._payload(),self.original)

    def test_restore_cli_requires_confirmation_and_roundtrips_game(self):
        backup=SaveOperations(self.manager).new_game(confirmed=True)
        command=[sys.executable,str(Path(__file__).resolve().parents[1]/'save_tools.py'),'restore',str(backup),'--data-dir',str(self.directory)]
        cancelled=subprocess.run(command,capture_output=True,text=True,timeout=15)
        self.assertNotEqual(cancelled.returncode,0)
        self.assertEqual(PetManager(self.directory)._payload(),fresh_collection())
        restored=subprocess.run(command+['--confirm-restore'],capture_output=True,text=True,timeout=15)
        self.assertEqual(restored.returncode,0,restored.stderr)
        self.assertEqual(PetManager(self.directory)._payload(),self.original)
        for name,payload in self.legacy.items():self.assertEqual((self.directory/name).read_bytes(),payload)

    def test_keyboard_interrupt_rolls_back_before_resuming_live_game(self):
        actual=save_operations.atomic_collection_write;interrupted=[False]
        def interrupt_once(path,payload):
            if path==self.directory/'pets.json' and not interrupted[0]:
                interrupted[0]=True;raise KeyboardInterrupt()
            return actual(path,payload)
        with patch('save_operations.atomic_collection_write',side_effect=interrupt_once):
            with self.assertRaises(KeyboardInterrupt):SaveOperations(self.manager).new_game(confirmed=True)
        self.assertEqual(PetManager(self.directory)._payload(),self.original)
        self.assertFalse((self.directory/JOURNAL).exists())
        self.assertFalse(self.manager.reset_in_progress)

    def test_reset_busy_guard_and_read_only_guard(self):
        self.manager.reset_in_progress=True
        with self.assertRaises(RuntimeError):SaveOperations(self.manager).new_game(confirmed=True)
        self.manager.reset_in_progress=False;self.manager.store.read_only=True
        with self.assertRaises(OSError):SaveOperations(self.manager).new_game(confirmed=True)
        self.assertFalse((self.directory/'backups').exists())
    def test_tampered_backup_and_path_traversal_are_rejected(self):
        backup=SaveOperations(self.manager).new_game(confirmed=True)
        (backup/LIVE).write_text('{}',encoding='utf-8')
        with self.assertRaises(ValueError):SaveOperations(self.manager).restore(backup,confirmed=True)
        (self.directory/JOURNAL).write_text(json.dumps({'schema_version':1,'phase':'prepared','backup':'../../outside'}),encoding='utf-8')
        with self.assertRaises(ValueError):recover_pending_reset(self.directory)
    def test_both_collections_corrupt_after_reset_never_reimport_old_legacy(self):
        SaveOperations(self.manager).new_game(confirmed=True)
        (self.directory/'pets.json').write_bytes(b'{broken primary')
        (self.directory/'pets.json.bak').write_bytes(b'{broken backup')
        with self.assertLogs('deskbug',level='WARNING'):restored=PetManager(self.directory)
        self.assertEqual(restored._payload(),fresh_collection())
        for name,payload in self.legacy.items():self.assertEqual((self.directory/name).read_bytes(),payload)

    def test_fresh_backup_recovery_does_not_restore_pre_reset_pets(self):
        SaveOperations(self.manager).new_game(confirmed=True)
        (self.directory/'pets.json').write_bytes(b'{broken')
        with self.assertLogs('deskbug',level='WARNING'):restored=PetManager(self.directory)
        self.assertEqual(restored._payload(),fresh_collection())
        restored.claim_starter_egg()
        self.assertEqual(len(restored.nursery.eggs),1)
        self.assertEqual(len(restored.pets),1)

if __name__=='__main__':unittest.main()
