"""All clocks injected; all saves isolated. No time.sleep or live shell calls."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from dataclasses import replace
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch
from eggs import Egg, STARTER_EGG_ID, as_utc
from pet import WEBBY_ID
from pet_manager import PetManager
from pet_storage import validate_collection
from persistence import read_json,write_json

START=datetime(2026,11,23,9,0,tzinfo=timezone.utc)

class EggTimingTests(unittest.TestCase):
    def setUp(self):self.egg=Egg(STARTER_EGG_ID,'caterpillar',START,120)
    def test_elapsed_boundaries_and_explicit_ready(self):
        for seconds,expected in ((0,0),(30,.25),(120,1),(999999,1)):
            now=START+timedelta(seconds=seconds)
            self.assertEqual(self.egg.progress(now),expected)
            self.assertEqual(self.egg.observe(now).status,'ready' if expected==1 else 'incubating')
        self.assertIsNone(self.egg.observe(START+timedelta(days=1)).linked_pet_id)
    def test_negative_time_and_observed_floor_survive_backward_clock(self):
        before=START-timedelta(days=7)
        self.assertEqual(self.egg.progress(before),0)
        observed=self.egg.observe(START+timedelta(seconds=60))
        self.assertEqual(observed.progress(before),.5)
        restored=Egg.from_record(observed.to_record())
        self.assertEqual(restored.remaining(before),60)
        ready=self.egg.observe(START+timedelta(seconds=120))
        self.assertEqual(ready.observe(before).status,'ready')
    def test_utc_roundtrip_and_offsets(self):
        record=self.egg.to_record();record['created_at']='2026-11-23T12:00:00+03:00'
        egg=Egg.from_record(record)
        self.assertEqual(egg.created_at,START)
        self.assertTrue(egg.to_record()['created_at'].endswith('+00:00'))
    def test_invalid_timestamps_and_durations_are_rejected(self):
        for invalid in ('bad','2026-11-23T09:00:00',None,42):
            record=self.egg.to_record();record['created_at']=invalid
            with self.assertRaises(ValueError):Egg.from_record(record)
        for duration in (0,-1,True,1.5,float('inf'),604801):
            record=self.egg.to_record();record['incubation_seconds']=duration
            with self.assertRaises(ValueError):Egg.from_record(record)
        with self.assertRaises(ValueError):self.egg.progress(datetime(2026,11,23))
    def test_invalid_species_metadata_and_link_are_rejected(self):
        for field,value in (('species_id','unknown'),('status','cracked'),('linked_pet_id',WEBBY_ID),('observed_seconds',float('nan')),('rarity',42)):
            record=self.egg.to_record();record[field]=value
            with self.assertRaises(ValueError):Egg.from_record(record)

class EggManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name);self.now=START
        self.manager=PetManager(self.folder,clock=lambda:self.now,incubation_seconds=120)
    def tearDown(self):self.temp.cleanup()
    def restart(self):return PetManager(self.folder,clock=lambda:self.now,incubation_seconds=120)
    def test_no_automatic_grant_and_one_time_claim(self):
        self.assertEqual(self.manager.nursery.eggs,())
        self.assertFalse(self.manager.nursery.starter_claimed)
        self.assertNotIn('incubation',read_json(self.folder/'pets.json'))
        egg=self.manager.claim_starter_egg()
        for _ in range(5):self.assertEqual(self.manager.claim_starter_egg().id,egg.id)
        restored=self.restart()
        self.assertTrue(restored.nursery.starter_claimed)
        self.assertEqual(len(restored.nursery.eggs),1)
        self.assertEqual(restored.claim_starter_egg().id,egg.id)
        self.assertEqual(len(restored.pets),1)
    def test_offline_progress_requires_explicit_hatch_and_is_idempotent(self):
        egg=self.manager.claim_starter_egg();self.now+=timedelta(hours=8)
        restored=self.restart();restored.nursery.refresh()
        self.assertEqual(restored.nursery.eggs[0].status,'ready')
        self.assertEqual(len(restored.pets),1)
        pet=restored.hatch_egg(egg.id)
        self.assertEqual((pet.species,pet.name),('caterpillar','Moss'))
        self.assertEqual(restored.selected_pet.id,WEBBY_ID)
        for _ in range(10):self.assertIs(restored.hatch_egg(egg.id),pet)
        again=self.restart()
        self.assertEqual(len(again.pets),2)
        self.assertEqual(again.hatch_egg(egg.id).id,pet.id)
        self.assertEqual(again.nursery.eggs[0].linked_pet_id,pet.id)
        self.assertEqual(again.claim_starter_egg().status,'hatched')
    def test_early_and_unknown_hatching_do_not_change_collection(self):
        egg=self.manager.claim_starter_egg();before=(self.folder/'pets.json').read_bytes()
        with self.assertRaises(ValueError):self.manager.hatch_egg(egg.id)
        with self.assertRaises(KeyError):self.manager.hatch_egg('missing')
        self.assertEqual((self.folder/'pets.json').read_bytes(),before)
        self.assertEqual(len(self.manager.pets),1)
    def test_claim_failure_rolls_back_and_can_be_retried(self):
        before=(self.folder/'pets.json').read_bytes()
        with patch.object(self.manager.store,'save',return_value=False):
            with self.assertRaises(OSError):self.manager.claim_starter_egg()
        self.assertFalse(self.manager.nursery.starter_claimed)
        self.assertEqual((self.folder/'pets.json').read_bytes(),before)
        self.assertEqual(self.manager.claim_starter_egg().id,STARTER_EGG_ID)
    def test_hatch_failure_rolls_back_pet_and_link_then_retries_once(self):
        egg=self.manager.claim_starter_egg();self.now+=timedelta(seconds=120)
        self.manager.nursery.refresh();before=(self.folder/'pets.json').read_bytes()
        with patch.object(self.manager.store,'save',return_value=False):
            with self.assertRaises(OSError):self.manager.hatch_egg(egg.id)
        self.assertEqual(len(self.manager.pets),1)
        self.assertEqual(self.manager.nursery.eggs[0].status,'ready')
        self.assertIsNone(self.manager.nursery.eggs[0].linked_pet_id)
        self.assertEqual((self.folder/'pets.json').read_bytes(),before)
        self.assertEqual(self.restart().hatch_egg(egg.id).id,egg.hatch_pet_id)
        self.assertEqual(len(self.restart().pets),2)
    def test_interrupt_after_atomic_commit_recovers_without_duplicate(self):
        egg=self.manager.claim_starter_egg();self.now+=timedelta(seconds=120)
        real_save=self.manager.store.save
        def commit_then_interrupt(data):
            self.assertTrue(real_save(data));raise SystemExit('simulated process exit')
        with patch.object(self.manager.store,'save',side_effect=commit_then_interrupt):
            with self.assertRaises(SystemExit):self.manager.hatch_egg(egg.id)
        restored=self.restart()
        self.assertEqual(restored.hatch_egg(egg.id).id,egg.hatch_pet_id)
        self.assertEqual(len(restored.pets),2)
    def test_uncertain_save_result_still_uses_same_pet_identity(self):
        egg=self.manager.claim_starter_egg();self.now+=timedelta(seconds=120)
        real_save=self.manager.store.save
        def save_then_false(data):real_save(data);return False
        with patch.object(self.manager.store,'save',side_effect=save_then_false):
            with self.assertRaises(OSError):self.manager.hatch_egg(egg.id)
        self.assertEqual(len(self.manager.pets),1)
        pet=self.manager.hatch_egg(egg.id)
        self.assertEqual(pet.id,egg.hatch_pet_id)
        self.assertEqual(len(self.restart().pets),2)
    def test_interrupt_before_primary_replace_keeps_ready_egg(self):
        egg=self.manager.claim_starter_egg();self.now+=timedelta(seconds=120);self.manager.nursery.refresh()
        real_replace=Path.replace
        def fail_primary(path,target):
            if target==self.folder/'pets.json':raise PermissionError('locked primary')
            return real_replace(path,target)
        with patch('pet_storage.Path.replace',new=fail_primary),self.assertLogs('deskbug',level='ERROR'):
            with self.assertRaises(OSError):self.manager.hatch_egg(egg.id)
        self.assertEqual(len(self.restart().pets),1)
        self.assertEqual(self.restart().hatch_egg(egg.id).id,egg.hatch_pet_id)
        self.assertEqual(list(self.folder.glob('*.tmp')),[])
    def test_corrupt_primary_recovers_ready_backup_and_hatches_once(self):
        egg=self.manager.claim_starter_egg();self.now+=timedelta(seconds=120);self.manager.nursery.refresh()
        self.manager.hatch_egg(egg.id)
        bad=b'{broken';(self.folder/'pets.json').write_bytes(bad)
        with self.assertLogs('deskbug',level='WARNING'):restored=self.restart()
        self.assertEqual(restored.nursery.eggs[0].status,'ready')
        self.assertEqual(len(restored.pets),1)
        self.assertEqual(restored.hatch_egg(egg.id).id,egg.hatch_pet_id)
        self.assertEqual(len(restored.pets),2)
        self.assertEqual(next(self.folder.glob('pets.json.corrupt-*')).read_bytes(),bad)
    def test_invalid_timestamp_in_primary_recovers_valid_backup(self):
        self.manager.claim_starter_egg();self.now+=timedelta(seconds=30);self.manager.nursery.refresh()
        data=read_json(self.folder/'pets.json');data['incubation']['eggs'][0]['created_at']='invalid'
        (self.folder/'pets.json').write_text(json.dumps(data),encoding='utf-8')
        with self.assertLogs('deskbug',level='WARNING'):restored=self.restart()
        self.assertEqual(len(restored.nursery.eggs),1)
        self.assertEqual(restored.default_pet.id,WEBBY_ID)
        self.assertEqual(restored.nursery.eggs[0].created_at,START)
    def test_clock_rollback_persists_floor_and_never_reverts_ready(self):
        self.manager.claim_starter_egg();self.now+=timedelta(seconds=60);self.manager.nursery.refresh()
        self.now=START-timedelta(days=1);restored=self.restart()
        self.assertEqual(restored.nursery.refresh()[0].observed_seconds,60)
        self.now=START+timedelta(days=1);restored.nursery.refresh()
        self.now=START-timedelta(days=10)
        self.assertEqual(self.restart().nursery.refresh()[0].status,'ready')
    def test_legacy_files_and_old_collection_are_preserved(self):
        before=(self.folder/'pets.json').read_bytes()
        self.assertNotIn('incubation',json.loads(before))
        for name in ('pet_data.json','progress.json','home.json'):(self.folder/name).write_bytes(b'{"untouched": true}')
        self.manager.claim_starter_egg();self.now+=timedelta(seconds=120);self.manager.hatch_egg(STARTER_EGG_ID)
        for name in ('pet_data.json','progress.json','home.json'):self.assertEqual((self.folder/name).read_bytes(),b'{"untouched": true}')
        self.assertEqual(len(self.restart().pets),2)
    def test_configuration_affects_only_new_egg_and_validates_input(self):
        write_json(self.folder/'settings.json',{'starter_incubation_seconds':5})
        manager=PetManager(self.folder,clock=lambda:self.now)
        self.assertEqual(manager.claim_starter_egg().incubation_seconds,5)
        self.assertEqual(self.restart().nursery.eggs[0].incubation_seconds,5)
        with self.assertRaises(ValueError):PetManager(self.folder,incubation_seconds=-1)
    def test_relationship_validation_rejects_duplicate_or_missing_pet(self):
        egg=self.manager.claim_starter_egg();self.now+=timedelta(seconds=120);self.manager.hatch_egg(egg.id)
        data=self.manager._payload();data['incubation']['eggs'][0]['linked_pet_id']=WEBBY_ID
        with self.assertRaises(ValueError):validate_collection(data)
    def test_ready_egg_can_hatch_after_clock_rollback(self):
        egg=self.manager.claim_starter_egg();self.now+=timedelta(seconds=120);self.manager.nursery.refresh()
        self.now=START-timedelta(days=5)
        self.assertEqual(self.restart().hatch_egg(egg.id).id,egg.hatch_pet_id)

    def test_invalid_clock_does_not_mutate_claim_or_hatch(self):
        self.manager.nursery.clock=lambda:datetime(2026,11,23)
        before=(self.folder/'pets.json').read_bytes()
        with self.assertRaises(ValueError):self.manager.claim_starter_egg()
        self.assertEqual((self.folder/'pets.json').read_bytes(),before)
        self.manager.nursery.clock=lambda:self.now;egg=self.manager.claim_starter_egg()
        before=(self.folder/'pets.json').read_bytes()
        self.manager.nursery.clock=lambda:'invalid'
        with self.assertRaises(ValueError):self.manager.hatch_egg(egg.id)
        self.assertEqual(len(self.manager.pets),1)
        self.assertEqual((self.folder/'pets.json').read_bytes(),before)

    def test_duplicate_eggs_and_reset_claim_marker_are_invalid(self):
        self.manager.claim_starter_egg();data=self.manager._payload()
        data['incubation']['eggs']*=2
        with self.assertRaises(ValueError):validate_collection(data)
        data=self.manager._payload();data['incubation']['starter_claimed']=False
        with self.assertRaises(ValueError):validate_collection(data)

    def test_future_egg_schema_is_preserved_and_actions_fail_closed(self):
        data=self.manager._payload();data['incubation']={'schema_version':99,'future_data':'keep'}
        (self.folder/'pets.json').write_text(json.dumps(data),encoding='utf-8')
        restored=self.restart()
        with self.assertRaises(ValueError):restored.claim_starter_egg()
        restored.update(WEBBY_ID,energy=50)
        self.assertEqual(read_json(self.folder/'pets.json')['incubation'],data['incubation'])

class EggPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def test_empty_claim_progress_hatch_retry_and_timer_lifecycle(self):
        from egg_panel import EggsPanel
        with tempfile.TemporaryDirectory() as directory:
            now=[START];manager=PetManager(directory,clock=lambda:now[0],incubation_seconds=120)
            panel=EggsPanel(manager);panel.show();self.app.processEvents()
            self.assertTrue(panel.claim.isVisible());self.assertTrue(panel.empty.isVisible())
            self.assertEqual(len(manager.pets),1)
            self.assertEqual(panel.timer.interval(),5000)
            panel.claim.click();self.assertFalse(panel.claim.isVisible())
            card=panel.cards[STARTER_EGG_ID];self.assertFalse(card.button.isEnabled())
            now[0]+=timedelta(seconds=60);panel.refresh();self.assertEqual(card.progress.value(),500)
            now[0]+=timedelta(seconds=60);panel.refresh();self.assertTrue(card.button.isEnabled())
            with patch.object(manager.store,'save',return_value=False):card.button.click()
            self.assertTrue(card.button.isEnabled());self.assertEqual(len(manager.pets),1)
            card.button.click();self.assertEqual(len(manager.pets),2)
            self.assertEqual(card.button.text(),'Hatched');self.assertFalse(card.button.isEnabled())
            panel.hide();self.assertFalse(panel.timer.isActive())
            panel.show();panel.stop();self.assertFalse(panel.timer.isActive());panel.close()
    def test_tab_is_integrated_and_webby_stays_only_rendered_pet(self):
        from main import Spider
        from pet_panel import PetPanel
        with tempfile.TemporaryDirectory() as directory,patch.dict(os.environ,LOCALAPPDATA=directory),patch('main.get_desktop_icons',return_value=[]):
            spider=Spider();spider.timer.stop();spider.desktop_layer.timer.stop()
            panel=PetPanel(spider);spider.pet_panel=panel
            panel.show();self.app.processEvents()
            self.assertEqual(panel.tabs.tabText(1),'Eggs')
            self.assertFalse(panel.eggs_panel.timer.isActive())
            now=[START];spider.pet_manager.nursery.clock=lambda:now[0]
            panel.tabs.setCurrentIndex(1);self.app.processEvents()
            panel.eggs_panel.claim.click();now[0]+=timedelta(seconds=120);panel.eggs_panel.refresh()
            panel.eggs_panel.cards[STARTER_EGG_ID].button.click()
            self.assertEqual(len(spider.pet_manager.pets),2)
            self.assertEqual(spider.pet.id,WEBBY_ID)
            panel.stop_resources();self.assertFalse(panel.eggs_panel.timer.isActive())
            panel.close();spider.desktop_layer.stop();spider.close()

if __name__=='__main__':unittest.main()
