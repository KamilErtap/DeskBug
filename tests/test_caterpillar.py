"""Single-window species switching and independent caterpillar simulation."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import gc
import subprocess
import sys
import weakref
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtCore import Qt,QPoint,QTimer
from PySide6.QtGui import QImage,QPainter,QColor
from animation import CharacterAnimation,STATES
from behavior import movement_speed,pause_probability,exploration_reward,caterpillar_segments,step_towards
from species import SPECIES
from pet import WEBBY_ID
from pet_manager import PetManager
from progression import Progression
from graphics import draw_caterpillar

class CaterpillarLogicTests(unittest.TestCase):
    def test_movement_and_pause_profiles_are_distinct(self):
        spider=SPECIES['spider'];cat=SPECIES['caterpillar']
        for level in (1,5,10,20):
            speed=movement_speed(85,75,2.2,cat.animation_profile(level).speed)
            self.assertLess(speed,movement_speed(85,75,2.2,spider.animation_profile(level).speed))
            self.assertGreater(speed,0)
        self.assertGreater(pause_probability(75,cat.capabilities.pause_bonus),pause_probability(75))
        self.assertEqual(step_towards(0,0,1,0,20),(1,0))
        self.assertFalse(cat.capabilities.builds_silk);self.assertFalse(cat.capabilities.uses_nest)
        self.assertTrue(spider.capabilities.specialization)
    def test_wave_positions_and_exploration_are_deterministic(self):
        self.assertEqual(caterpillar_segments(1,.8),caterpillar_segments(1,.8))
        self.assertNotEqual(caterpillar_segments(0,1),caterpillar_segments(1,1))
        normal=caterpillar_segments(0);sleep=caterpillar_segments(0,sleeping=1)
        self.assertLess(sleep[-1][0]-sleep[0][0],normal[-1][0]-normal[0][0])
        self.assertEqual(exploration_reward(190,25),(1,15))
        self.assertEqual(exploration_reward(15,0),(0,15))
        with self.assertRaises(ValueError):exploration_reward(0,float('nan'))
    def test_animation_states_use_shared_time_based_controller(self):
        definition=SPECIES['caterpillar']
        a=CharacterAnimation(1,definition.animation_profile);b=CharacterAnimation(1,definition.animation_profile)
        a.advance(.6,'walking')
        for _ in range(60):b.advance(.01,'walking')
        self.assertAlmostEqual(a.phase,b.phase)
        self.assertAlmostEqual(a.weights['walking'],b.weights['walking'])
        a.advance(.1,'sleeping');self.assertEqual(a.state,'sleeping')
        a.advance(.1,'idle');self.assertEqual(a.state,'waking')
        a.advance(1.3);a.trigger('eating');a.advance(.1);self.assertEqual(a.state,'eating')
        a.advance(.1,'frightened');self.assertEqual(a.state,'frightened')
    def test_caterpillar_has_growth_not_spider_specializations(self):
        with tempfile.TemporaryDirectory() as folder:
            manager=PetManager(folder);pet=manager.create('caterpillar','Moss')
            progress=Progression(pet=pet,save_callback=manager.save)
            self.assertEqual(progress.stage(),'Young')
            self.assertIn('Growing',progress.evolution_progress()[1])
            progress.level=10;self.assertEqual(progress.stage(),'Mature')
            self.assertFalse(progress.specialization_unlocked)
            self.assertFalse(progress.select_specialization('hunter'))

class CaterpillarQtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,LOCALAPPDATA=self.folder.name);self.env.start()
        self.icons=patch('main.get_desktop_icons',return_value=[]);self.scan=self.icons.start()
        from main import Spider
        from pet_panel import PetPanel
        self.pet=Spider();self.pet.timer.stop();self.pet.desktop_layer.timer.stop()
        self.panel=PetPanel(self.pet);self.pet.pet_panel=self.panel
        now=datetime(2026,12,6,tzinfo=timezone.utc)
        self.pet.pet_manager.nursery.clock=lambda:now
        self.pet.pet_manager.nursery.incubation_seconds=1
        egg=self.pet.pet_manager.claim_starter_egg()
        self.pet.pet_manager.nursery.clock=lambda:now+timedelta(seconds=1)
        self.cat=self.pet.pet_manager.hatch_egg(egg.id)
    def tearDown(self):
        self.pet.timer.stop();self.pet.desktop_layer.stop();self.panel.stop_resources()
        self.panel.close();self.pet.close();self.icons.stop();self.env.stop();self.folder.cleanup()
    def test_switch_binds_panel_without_resetting_per_pet_data(self):
        webby=self.pet.pet;webby.level=10;webby.xp=23;webby.evolution_state['specialization']='night_weaver'
        self.cat.hunger=40;self.cat.energy=33;self.cat.xp=12
        self.pet.switch_pet(self.cat.id)
        self.assertIs(self.pet.pet,self.cat);self.assertIs(self.panel.state,self.pet.state)
        self.assertEqual(self.panel.title.text(),'Moss');self.assertEqual(self.panel.energy_bar.value(),33)
        self.assertEqual(self.panel.xp_bar.value(),12);self.assertTrue(self.panel.specialization_button.isHidden())
        self.pet.switch_pet(WEBBY_ID)
        self.assertEqual((self.pet.progression.level,self.pet.progression.xp,self.pet.progression.specialization),(10,23,'night_weaver'))
        self.assertEqual(self.cat.hunger,40)
        self.assertEqual(len(self.pet.pet_manager.pets),2)
    def test_selected_caterpillar_restores_on_application_restart(self):
        self.pet.switch_pet(self.cat.id);self.panel.feed();self.pet.progression.add_xp(7)
        from main import Spider
        restart=Spider();restart.timer.stop();restart.desktop_layer.stop()
        try:
            self.assertEqual(restart.pet.id,self.cat.id)
            self.assertEqual(restart.definition.capabilities.renderer,'caterpillar')
            self.assertEqual(restart.pet.xp,self.cat.xp)
            egg=restart.pet_manager.nursery.eggs[0];self.assertEqual(egg.linked_pet_id,self.cat.id)
        finally:restart.close()
    def test_switch_reuses_native_window_timers_and_detaches_animation(self):
        hwnd=int(self.pet.winId());timer=self.pet.timer;timer_count=len(self.pet.findChildren(QTimer))
        old=weakref.ref(self.pet.character)
        for _ in range(15):
            self.pet.switch_pet(self.cat.id);self.pet.switch_pet(WEBBY_ID)
        gc.collect();self.assertIsNone(old())
        self.assertEqual(int(self.pet.winId()),hwnd);self.assertIs(self.pet.timer,timer)
        self.assertEqual(len(self.pet.findChildren(QTimer)),timer_count)
        self.assertEqual(len(self.pet.pet_manager.pets),2)
    def test_failed_switch_keeps_binding_selection_animation_and_timer(self):
        old=self.pet.character;self.pet.timer.start(120)
        with patch.object(self.pet.pet_manager.store,'save',return_value=False):
            with self.assertRaises(OSError):self.pet.switch_pet(self.cat.id)
        self.assertEqual(self.pet.pet.id,WEBBY_ID);self.assertIs(self.pet.character,old)
        self.assertEqual(self.pet.pet_manager.selected_pet.id,WEBBY_ID)
        self.assertTrue(self.pet.timer.isActive());self.assertEqual(self.pet.timer.interval(),120)
    def test_exception_during_selection_rolls_back_and_unknown_species_is_rejected(self):
        self.pet.timer.start(120)
        with patch.object(self.pet.pet_manager.store,'save',side_effect=OSError('unexpected I/O error')):
            with self.assertRaises(OSError):self.pet.switch_pet(self.cat.id)
        self.assertEqual(self.pet.pet_manager.selected_pet.id,WEBBY_ID)
        self.assertEqual(self.pet.pet.id,WEBBY_ID)
        self.assertEqual(self.pet.timer.interval(),120)
        self.assertTrue(self.pet.timer.isActive())
        with self.assertRaises(KeyError):self.pet.switch_pet('missing')

    def test_webby_webs_survive_hidden_then_rebind_to_moved_icons(self):
        a={'name':'a','x':50,'y':50};b={'name':'b','x':150,'y':150}
        self.pet.desktop_icons=[a,b];self.pet.connect_web(a);self.pet.connect_web(b)
        self.pet.pet.habitat['home_name']='a'
        old_xp=self.pet.pet.xp
        self.pet.switch_pet(self.cat.id)
        self.pet.connect_web(a);self.assertEqual(self.pet.web_edges,[])
        self.assertIsNone(self.pet.home_icon)
        with patch.object(self.pet,'draw_webs') as webs,patch.object(self.pet,'draw_home') as home:
            self.pet.grab();webs.assert_not_called();home.assert_not_called()
        self.scan.return_value=[dict(a,x=60),dict(b,x=160)]
        self.pet.switch_pet(WEBBY_ID)
        self.assertEqual(len(self.pet.web_edges),1)
        scale=self.app.primaryScreen().devicePixelRatio()
        self.assertAlmostEqual(self.pet.web_edges[0]['start']['x'],60/scale)
        self.assertEqual(self.pet.home_icon['name'],'a')
        self.assertEqual(self.pet.pet.xp,old_xp)
    def test_stats_xp_care_and_needs_are_independent(self):
        webby=self.pet.pet;original=webby.to_record()
        self.cat.hunger=50;self.cat.happiness=50
        self.pet.switch_pet(self.cat.id)
        self.panel.feed();self.panel.love();self.panel.update_needs()
        self.assertEqual(self.cat.xp,3)
        self.assertEqual((self.cat.hunger,self.cat.happiness),(31,64))
        self.pet.record_exploration(199);self.assertEqual(self.cat.xp,3)
        self.pet.record_exploration(1);self.assertEqual(self.cat.xp,5)
        self.assertEqual(webby.to_record(),original)
        self.cat.hunger=0;self.cat.happiness=100;before=self.cat.xp
        self.panel.feed();self.panel.love();self.assertEqual(self.cat.xp,before)
    def test_low_energy_sleeps_in_place_and_wakes(self):
        self.cat.energy=20;self.pet.switch_pet(self.cat.id)
        position=(self.pet.x,self.pet.y)
        self.pet.update_spider();self.assertTrue(self.pet.sleeping)
        self.assertEqual((self.pet.x,self.pet.y),position)
        self.cat.energy=55
        for _ in range(25):self.pet.update_spider()
        self.assertFalse(self.pet.sleeping);self.assertGreaterEqual(self.cat.energy,60)
        self.assertEqual(self.pet.character.state,'waking')
    def test_cursor_reaction_and_both_layering_modes(self):
        self.pet.switch_pet(self.cat.id)
        cursor=self.pet.mapToGlobal(QPoint(round(self.pet.x+10),round(self.pet.y)))
        with patch('main.QCursor.pos',return_value=cursor):self.pet.update_spider()
        self.assertGreater(self.pet.scared_frames,0)
        backend=type('Backend',(),{'place_desktop':lambda self,hwnd:True})()
        self.pet.desktop_layer.backend=backend
        for mode in ('desktop','overlay','desktop'):
            self.pet.settings.rendering_mode=mode;self.pet.apply_settings()
            self.assertEqual(bool(self.pet.windowFlags() & Qt.WindowType.WindowStaysOnTopHint),mode=='overlay')
            self.assertTrue(self.pet.windowFlags() & Qt.WindowType.WindowTransparentForInput)
            self.assertTrue(self.pet.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
    def test_owned_cards_switch_and_refresh_new_hatch(self):
        self.panel.pets_panel.refresh();cards=self.panel.pets_panel.cards
        self.assertEqual(len(cards),2)
        cards[self.cat.id].button.click()
        self.assertEqual(self.pet.pet.id,self.cat.id)
        self.assertEqual(cards[self.cat.id].button.text(),'On your desktop')
        self.assertIn('Caterpillar',cards[self.cat.id].details.text())
        cards[WEBBY_ID].button.click();self.assertEqual(self.pet.pet.id,WEBBY_ID)
    def test_unknown_saved_selection_falls_back_without_losing_pet_data(self):
        future=self.pet.pet_manager.create('caterpillar','Future saved companion')
        future.species='future_species'
        self.pet.pet_manager.select(future.id)
        from main import Spider
        restart=Spider();restart.timer.stop();restart.desktop_layer.stop()
        try:
            self.assertEqual(restart.pet.id,WEBBY_ID)
            self.assertEqual(restart.pet_manager.selected_pet.id,future.id)
            self.assertEqual(restart.pet_manager.get(future.id).species,'future_species')
            with self.assertRaises(ValueError):restart.switch_pet(future.id)
        finally:restart.close()

    def test_all_caterpillar_animation_states_render_distinctly(self):
        definition=SPECIES['caterpillar'];signatures=[]
        for state in STATES:
            controller=CharacterAnimation(1,definition.animation_profile)
            if state in ('waking','eating','celebrating'):
                controller.trigger(state);controller.advance(.3)
            else:controller.advance(.3,state)
            actor=SimpleNamespace(character=controller,x=70,y=50,heading=0)
            canvas=QImage(140,100,QImage.Format.Format_ARGB32_Premultiplied);canvas.fill(QColor('#1d1b23'))
            painter=QPainter(canvas);draw_caterpillar(actor,painter);painter.end()
            self.assertNotEqual(canvas.pixelColor(70,50),QColor('#1d1b23'))
            signatures.append(bytes(canvas.bits()))
        self.assertEqual(len(set(signatures)),len(STATES))
    def test_shutdown_stops_after_repeated_switching(self):
        self.pet.switch_pet(self.cat.id);self.pet.switch_pet(WEBBY_ID);self.pet.switch_pet(self.cat.id)
        self.panel.show();self.app.processEvents()
        self.panel.tabs.setCurrentIndex(1);self.app.processEvents()
        self.panel.stop_resources();self.pet.timer.stop();self.pet.desktop_layer.stop()
        self.assertFalse(self.panel.eggs_panel.timer.isActive())
        self.assertFalse(self.panel.needs_timer.isActive())
        self.assertFalse(self.panel.xp_timer.isActive())
        self.assertFalse(self.pet.timer.isActive())
        self.assertFalse(self.pet.desktop_layer.timer.isActive())

class CaterpillarLifecycleTests(unittest.TestCase):
    def test_real_app_restores_selected_hatch_and_shuts_down_cleanly(self):
        script = """
import os
from pathlib import Path
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
import main
from pet_manager import PetManager
from pet_panel import PetPanel
from pet import WEBBY_ID
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
manager=PetManager()
now=datetime(2026,12,6,tzinfo=timezone.utc)
manager.nursery.clock=lambda:now
manager.nursery.incubation_seconds=1
egg=manager.claim_starter_egg()
manager.nursery.clock=lambda:now+timedelta(seconds=1)
cat=manager.hatch_egg(egg.id);manager.select(cat.id)
class TimedApplication(QApplication):
 def __init__(self,args):
  super().__init__(args)
  QTimer.singleShot(35,self.exercise)
  QTimer.singleShot(250,self.quit)
 def exercise(self):
  panel=next(w for w in self.allWidgets() if isinstance(w,PetPanel))
  assert panel.spider.pet.id==cat.id
  panel.spider.switch_pet(WEBBY_ID);panel.spider.switch_pet(cat.id)
  panel.feed();panel.tabs.setCurrentIndex(2)
  def verify():
   assert not panel.spider.timer.isActive()
   assert not panel.spider.desktop_layer.timer.isActive()
   assert not panel.needs_timer.isActive()
   assert not panel.xp_timer.isActive()
   assert not panel.eggs_panel.timer.isActive()
   Path(os.environ['LOCALAPPDATA'],'clean-switch-shutdown').write_text('ok')
  self.aboutToQuit.connect(verify)
with patch('main.QApplication',TimedApplication),patch('main.get_desktop_icons',return_value=[]):
 assert main.main()==0
restored=PetManager()
assert restored.selected_pet.id==cat.id
assert restored.nursery.eggs[0].linked_pet_id==cat.id
assert len(restored.pets)==2
"""
        with tempfile.TemporaryDirectory() as directory:
            result=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1],env=dict(os.environ,LOCALAPPDATA=directory,QT_QPA_PLATFORM='offscreen'),capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertTrue((Path(directory)/'clean-switch-shutdown').exists(),result.stderr)

if __name__=='__main__':unittest.main()
