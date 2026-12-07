import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from copy import deepcopy
from datetime import datetime,timezone,timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QImage,QPainter,QColor
from metamorphosis import Cocoon
from pet_manager import PetManager
from pet import Pet,WEBBY_ID
from species import SPECIES,definition_for_pet
from persistence import read_json,write_json
from save_operations import SaveOperations
from animation import CharacterAnimation,STATES
from graphics import draw_cocoon,draw_butterfly
from behavior import advance_motion

START=datetime(2026,12,7,9,tzinfo=timezone.utc)

class MetamorphosisTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.directory=Path(self.temp.name);self.now=START
        self.manager=PetManager(self.directory,clock=lambda:self.now)
        egg=self.manager.claim_starter_egg();self.now+=timedelta(seconds=120)
        self.pet=self.manager.hatch_egg(egg.id);self.egg_id=egg.id
        self.service=self.manager.metamorphosis;self.service.duration_seconds=60
    def tearDown(self):self.temp.cleanup()
    def eligible(self):self.manager.update(self.pet.id,level=5)
    def test_threshold_and_explicit_start(self):
        self.assertEqual(self.service.view(self.pet.id)[0],'caterpillar')
        with self.assertRaises(ValueError):self.service.start(self.pet.id,confirmed=True)
        self.eligible();self.assertEqual(self.service.view(self.pet.id)[0],'ready_to_pupate')
        with self.assertRaises(PermissionError):self.service.start(self.pet.id)
        self.assertNotIn('metamorphosis',self.pet.evolution_state)
        self.service.start(self.pet.id,confirmed=True)
        self.assertEqual(self.service.view(self.pet.id)[0],'cocoon')
        with self.assertRaises(ValueError):self.service.start(self.pet.id,confirmed=True)
    def test_offline_completion_identity_stats_and_ownership(self):
        self.eligible();self.manager.update(self.pet.id,hunger=44,energy=23,happiness=71,xp=37)
        self.pet.evolution_state['history']={'care':9};self.manager.save()
        before=self.pet.to_record();self.service.start(self.pet.id,confirmed=True)
        self.now+=timedelta(days=1)
        restored=PetManager(self.directory,clock=lambda:self.now)
        self.assertEqual(restored.metamorphosis.view(self.pet.id)[0],'ready_to_emerge')
        self.assertEqual(len(restored.pets),2)
        with self.assertRaises(PermissionError):restored.metamorphosis.emerge(self.pet.id)
        evolved=restored.metamorphosis.emerge(self.pet.id,confirmed=True)
        for key in ('id','name','species','level','xp','hunger','energy','happiness','origin','extra','habitat'):
            if key=='extra':self.assertEqual(evolved.extra,self.pet.extra)
            else:self.assertEqual(getattr(evolved,key),getattr(self.pet,key))
        self.assertEqual(evolved.evolution_state['history'],{'care':9})
        self.assertEqual(evolved.life_stage,'Butterfly')
        self.assertEqual(evolved.species,'caterpillar')
        self.assertEqual(restored.nursery.eggs[0].linked_pet_id,evolved.id)
        self.assertEqual(len(SPECIES),2)
        with self.assertRaises(ValueError):restored.metamorphosis.emerge(evolved.id,confirmed=True)
        again=PetManager(self.directory)
        self.assertEqual(again.get(evolved.id).life_stage,'Butterfly')
        self.assertEqual(len(again.pets),2)
    def test_early_emergence_and_wrong_lineage_are_rejected(self):
        self.assertEqual(self.service.view(WEBBY_ID)[0],'unavailable')
        with self.assertRaises(ValueError):self.service.start(WEBBY_ID,confirmed=True)
        self.eligible();self.service.start(self.pet.id,confirmed=True)
        with self.assertRaises(ValueError):self.service.emerge(self.pet.id,confirmed=True)
        self.assertEqual(self.service.view(self.pet.id)[0],'cocoon')
    def test_clock_rollback_progress_floor_and_ready_state(self):
        self.eligible();self.service.start(self.pet.id,confirmed=True)
        start=self.now;self.now+=timedelta(seconds=30);self.service.refresh(self.pet.id)
        self.now=start-timedelta(days=1)
        self.assertEqual(self.service.view(self.pet.id)[1].observed_seconds,30)
        self.now=start+timedelta(seconds=60);self.service.refresh(self.pet.id)
        self.now=start-timedelta(days=2)
        self.assertEqual(self.service.view(self.pet.id)[0],'ready_to_emerge')
        self.service.emerge(self.pet.id,confirmed=True)
        record=Cocoon.from_record(self.pet.evolution_state['metamorphosis'])
        self.assertGreaterEqual(record.emerged_at,record.started_at)
    def test_invalid_records_are_rejected(self):
        self.eligible();self.service.start(self.pet.id,confirmed=True)
        record=self.pet.to_record()
        for key,value in (('started_at','bad'),('started_at','2026-12-07T00:00:00'),('duration_seconds',0),('state','invalid'),('observed_seconds',float('nan')),('emerged_at',START.isoformat())):
            changed=deepcopy(record);changed['evolution_state']['metamorphosis'][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):Pet.from_record(changed)
    def test_failed_transition_rolls_back_in_memory_and_disk(self):
        self.eligible();before=(self.directory/'pets.json').read_bytes()
        with patch.object(self.manager.store,'save',return_value=False):
            with self.assertRaises(OSError):self.service.start(self.pet.id,confirmed=True)
        self.assertNotIn('metamorphosis',self.pet.evolution_state)
        self.assertEqual((self.directory/'pets.json').read_bytes(),before)
        self.service.start(self.pet.id,confirmed=True);self.now+=timedelta(seconds=60)
        with patch.object(self.manager.store,'save',return_value=False):
            with self.assertRaises(OSError):self.service.emerge(self.pet.id,confirmed=True)
        self.assertNotEqual(self.pet.life_stage,'Butterfly')
        self.service.emerge(self.pet.id,confirmed=True)
        self.assertEqual(self.pet.life_stage,'Butterfly')
    def test_crash_after_atomic_transition_restarts_without_duplicates(self):
        self.eligible();self.service.start(self.pet.id,confirmed=True);self.now+=timedelta(seconds=60)
        real=self.manager.store.save
        def interrupted(data):real(data);raise SystemExit('simulated crash after replacement')
        with patch.object(self.manager.store,'save',side_effect=interrupted):
            with self.assertRaises(SystemExit):self.service.emerge(self.pet.id,confirmed=True)
        restored=PetManager(self.directory)
        self.assertEqual(restored.get(self.pet.id).life_stage,'Butterfly')
        self.assertEqual(restored.nursery.eggs[0].linked_pet_id,self.pet.id)
        self.assertEqual(len(restored.pets),2)
    def test_corruption_recovers_valid_cocoon_backup(self):
        self.eligible();self.service.start(self.pet.id,confirmed=True);self.now+=timedelta(seconds=60)
        self.service.emerge(self.pet.id,confirmed=True)
        bad=b'{bad';(self.directory/'pets.json').write_bytes(bad)
        with self.assertLogs('deskbug',level='WARNING'):restored=PetManager(self.directory,clock=lambda:self.now)
        self.assertEqual(restored.metamorphosis.view(self.pet.id)[0],'ready_to_emerge')
        self.assertEqual(next(self.directory.glob('pets.json.corrupt-*')).read_bytes(),bad)
        restored.metamorphosis.emerge(self.pet.id,confirmed=True)
        self.assertEqual(len(restored.pets),2)
    def test_new_game_backup_restore_keeps_lifecycle_and_original_legacy(self):
        legacy=self.directory/'home.json';legacy.write_bytes(b'{"old":"preserve"}')
        self.eligible();self.service.start(self.pet.id,confirmed=True)
        self.now+=timedelta(seconds=20);self.service.refresh(self.pet.id)
        backup=SaveOperations(self.manager).new_game(confirmed=True)
        self.assertEqual(len(self.manager.pets),1)
        SaveOperations(self.manager).restore(backup,confirmed=True)
        self.assertEqual(self.manager.get(self.pet.id).life_stage,'Cocoon')
        self.assertEqual(self.manager.nursery.eggs[0].linked_pet_id,self.pet.id)
        self.assertEqual(legacy.read_bytes(),b'{"old":"preserve"}')
    def test_future_lifecycle_version_is_not_overwritten(self):
        payload=self.manager._payload()
        payload['pets'][1]['evolution_state']['metamorphosis']={'schema_version':99,'future':'preserve'}
        before=json.dumps(payload).encode('utf-8');(self.directory/'pets.json').write_bytes(before)
        with self.assertLogs('deskbug',level='WARNING'):restored=PetManager(self.directory)
        self.assertTrue(restored.store.read_only);self.assertFalse(restored.save())
        self.assertEqual((self.directory/'pets.json').read_bytes(),before)

    def test_completed_state_with_incomplete_progress_is_invalid(self):
        self.eligible();self.service.start(self.pet.id,confirmed=True)
        record=self.pet.to_record();record['evolution_state']['metamorphosis']['state']='ready_to_emerge'
        with self.assertRaises(ValueError):Pet.from_record(record)

    def test_configuration_applies_at_start_and_existing_duration_is_fixed(self):
        write_json(self.directory/'settings.json',{'pupation_level':2,'cocoon_seconds':5})
        manager=PetManager(self.directory,clock=lambda:self.now)
        manager.update(self.pet.id,level=2);manager.metamorphosis.start(self.pet.id,confirmed=True)
        self.assertEqual(manager.get(self.pet.id).evolution_state['metamorphosis']['duration_seconds'],5)
        self.assertEqual(PetManager(self.directory).get(self.pet.id).evolution_state['metamorphosis']['duration_seconds'],5)
    def test_flight_motion_is_deterministic_and_distinct(self):
        self.assertEqual(advance_motion(0,0,100,0,2,'flight',1),advance_motion(0,0,100,0,2,'flight',1))
        self.assertNotEqual(advance_motion(0,0,100,0,2,'flight',1),advance_motion(0,0,100,0,2,'crawl',1))
        self.assertEqual(advance_motion(0,0,1,0,2,'flight',1),(1,0))

class MetamorphosisQtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,LOCALAPPDATA=self.temp.name);self.env.start()
        self.icons=patch('main.get_desktop_icons',return_value=[]);self.icons.start()
        from main import Spider
        from pet_panel import PetPanel
        self.scene=Spider();self.scene.timer.stop();self.scene.desktop_layer.timer.stop()
        manager=self.scene.pet_manager;self.now=START
        manager.nursery.clock=lambda:self.now
        egg=manager.claim_starter_egg();self.now+=timedelta(seconds=120)
        self.pet=manager.hatch_egg(egg.id);manager.update(self.pet.id,level=5)
        manager.metamorphosis.clock=lambda:self.now;manager.metamorphosis.duration_seconds=60
        self.panel=PetPanel(self.scene);self.scene.pet_panel=self.panel
        self.scene.switch_pet(self.pet.id)
    def tearDown(self):
        self.panel.stop_resources();self.panel.close();self.scene.timer.stop();self.scene.desktop_layer.stop();self.scene.close()
        self.icons.stop();self.env.stop();self.temp.cleanup()
    def start(self):
        from metamorphosis_panel import LifecycleDialog
        with patch.object(LifecycleDialog,'exec',return_value=1):self.panel.meta_panel.request_transition()
    def emerge(self):
        from metamorphosis_panel import LifecycleDialog
        self.now+=timedelta(seconds=60);self.panel.meta_panel.refresh(force=True)
        with patch.object(LifecycleDialog,'exec',return_value=1):self.panel.meta_panel.request_transition()
    def test_explicit_cancel_start_stationary_stats_and_emergence(self):
        from metamorphosis_panel import LifecycleDialog
        old=self.pet.to_record();hwnd=int(self.scene.winId());timers=len(self.scene.findChildren(QTimer))
        with patch.object(LifecycleDialog,'exec',return_value=0):self.panel.meta_panel.request_transition()
        self.assertEqual(self.pet.to_record(),old)
        self.start();self.assertTrue(self.scene.definition.capabilities.stationary)
        position=(self.scene.x,self.scene.y)
        for _ in range(30):self.scene.update_spider();self.panel.update_needs()
        self.panel.feed();self.panel.love();self.panel.sleep()
        self.assertEqual((self.scene.x,self.scene.y),position)
        self.assertEqual((self.pet.hunger,self.pet.energy,self.pet.happiness,self.pet.level,self.pet.xp),(old['hunger'],old['energy'],old['happiness'],old['level'],old['xp']))
        self.emerge();self.assertEqual(self.scene.definition.capabilities.renderer,'butterfly')
        self.assertEqual(self.scene.pet.id,old['id']);self.assertEqual(int(self.scene.winId()),hwnd)
        self.assertEqual(len(self.scene.findChildren(QTimer)),timers)
        self.assertEqual(len(self.scene.pet_manager.pets),2)
    def test_restart_selected_cocoon_and_butterfly(self):
        from main import Spider
        self.start();restart=Spider();restart.timer.stop();restart.desktop_layer.stop()
        try:self.assertTrue(restart.definition.capabilities.stationary);self.assertEqual(restart.pet.id,self.pet.id)
        finally:restart.close()
        self.emerge();restart=Spider();restart.timer.stop();restart.desktop_layer.stop()
        try:self.assertEqual(restart.definition.capabilities.motion,'flight');self.assertEqual(restart.pet.id,self.pet.id)
        finally:restart.close()
    def test_tr_en_ui_and_emergence_confirmation(self):
        from metamorphosis_panel import LifecycleDialog
        self.panel.language_combo.setCurrentIndex(self.panel.language_combo.findData('tr'))
        self.panel.meta_panel.refresh(force=True)
        self.assertEqual(self.panel.meta_panel.button.text(),'Kozaya gir')
        self.start();self.now+=timedelta(seconds=60);self.panel.meta_panel.refresh(force=True)
        self.assertEqual(self.panel.meta_panel.button.text(),'Kelebek olarak çık')
        dialog=LifecycleDialog(self.panel.i18n,'emerge',self.pet.name,60,self.panel)
        self.assertIn('Moss',dialog.description.text());self.assertTrue(dialog.cancel.isDefault())
        dialog.close();dialog.deleteLater()
        self.emerge();self.assertEqual(self.panel.meta_panel.state_label.text(),'Kelebek')
        self.panel.language_combo.setCurrentIndex(self.panel.language_combo.findData('en'))
        self.assertEqual(self.panel.meta_panel.state_label.text(),'Butterfly')
    def test_both_desktop_modes_and_switching_preserve_form(self):
        self.start();self.emerge()
        self.scene.desktop_layer.backend=SimpleNamespace(place_desktop=lambda hwnd:True)
        for mode in ('desktop','overlay'):
            self.scene.settings.rendering_mode=mode;self.scene.apply_settings()
            self.assertEqual(bool(self.scene.windowFlags() & Qt.WindowType.WindowStaysOnTopHint),mode=='overlay')
            self.assertTrue(self.scene.windowFlags() & Qt.WindowType.WindowTransparentForInput)
        self.scene.switch_pet(WEBBY_ID);self.scene.switch_pet(self.pet.id)
        self.assertEqual(self.scene.definition.capabilities.renderer,'butterfly')
        self.assertFalse(self.scene.definition.capabilities.builds_silk)
    def test_switch_during_confirmation_cannot_transform_another_pet(self):
        from metamorphosis_panel import LifecycleDialog
        def switch_then_accept():
            self.scene.switch_pet(WEBBY_ID)
            return 1
        with patch.object(LifecycleDialog,'exec',side_effect=switch_then_accept):self.panel.meta_panel.request_transition()
        self.assertNotIn('metamorphosis',self.pet.evolution_state)
        self.assertEqual(self.scene.pet.id,WEBBY_ID)
        self.assertFalse(self.panel.meta_panel._busy)

    def test_inactive_transformation_does_not_restore_old_sleep_flags(self):
        self.scene.sleeping=True;self.scene.switch_pet(WEBBY_ID)
        service=self.scene.pet_manager.metamorphosis
        service.start(self.pet.id,confirmed=True);self.now+=timedelta(seconds=60);service.emerge(self.pet.id,confirmed=True)
        self.scene.switch_pet(self.pet.id)
        self.assertFalse(self.scene.sleeping)
        self.assertEqual(self.scene.definition.capabilities.motion,'flight')

    def test_cocoon_and_all_butterfly_states_render(self):
        self.start();actor=SimpleNamespace(x=70,y=55,heading=-90,character=self.scene.character)
        image=QImage(140,110,QImage.Format.Format_ARGB32_Premultiplied);image.fill(QColor('#29252f'))
        painter=QPainter(image);draw_cocoon(actor,painter);painter.end()
        self.assertNotEqual(image.pixelColor(70,55),QColor('#29252f'))
        self.emerge();signatures=[]
        for state in STATES:
            character=CharacterAnimation(5,definition_for_pet(self.pet).animation_profile)
            if state in ('eating','waking','celebrating'):character.trigger(state);character.advance(.3,level=5)
            else:character.advance(.3,state,5)
            actor.character=character;image.fill(QColor('#29252f'))
            painter=QPainter(image);draw_butterfly(actor,painter);painter.end();signatures.append(bytes(image.bits()))
            self.assertNotEqual(image.pixelColor(70,55),QColor('#29252f'))
        self.assertNotEqual(signatures[0],signatures[3])

class MetamorphosisLifecycleTests(unittest.TestCase):
    def test_full_application_restores_forms_and_stops_all_timers(self):
        script = """
from datetime import datetime,timezone,timedelta
from pathlib import Path
import os
from unittest.mock import patch
import main
from pet_manager import PetManager
from pet_panel import PetPanel
from pet import WEBBY_ID
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
manager=PetManager();now=datetime(2026,12,7,tzinfo=timezone.utc)
manager.nursery.clock=lambda:now;egg=manager.claim_starter_egg();now+=timedelta(seconds=120)
pet=manager.hatch_egg(egg.id);manager.update(pet.id,level=5)
manager.metamorphosis.clock=lambda:now;manager.metamorphosis.start(pet.id,confirmed=True)
if os.environ['TEST_FORM']=='butterfly':
 now+=timedelta(seconds=300);manager.metamorphosis.emerge(pet.id,confirmed=True)
manager.select(pet.id)
class TimedApplication(QApplication):
 def __init__(self,args):
  super().__init__(args);QTimer.singleShot(35,self.exercise);QTimer.singleShot(200,self.quit)
 def exercise(self):
  panel=next(w for w in self.allWidgets() if isinstance(w,PetPanel));scene=panel.spider
  assert scene.pet.id==pet.id
  assert scene.definition.capabilities.renderer==os.environ['TEST_FORM']
  scene.switch_pet(WEBBY_ID);scene.switch_pet(pet.id)
  def verify():
   assert all(not timer.isActive() for timer in scene.findChildren(QTimer))
   assert all(not timer.isActive() for timer in panel.findChildren(QTimer))
   Path(os.environ['LOCALAPPDATA'],'lifecycle-clean').write_text('ok')
  self.aboutToQuit.connect(verify)
with patch('main.QApplication',TimedApplication),patch('main.get_desktop_icons',return_value=[]):
 assert main.main()==0
assert len(PetManager().pets)==2
"""
        for form in ('cocoon','butterfly'):
            with self.subTest(form=form),tempfile.TemporaryDirectory() as directory:
                result=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1],env=dict(os.environ,QT_QPA_PLATFORM='offscreen',LOCALAPPDATA=directory,TEST_FORM=form),capture_output=True,text=True,timeout=20)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertTrue((Path(directory)/'lifecycle-clean').exists(),result.stderr)

if __name__=='__main__':unittest.main()
