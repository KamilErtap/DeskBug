import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from animation import CharacterAnimation, STATES
from evolution import stage_for_level, SPECIALIZATIONS
from progression import Progression
from persistence import read_json, write_json

class EvolutionTests(unittest.TestCase):
    def test_stage_thresholds_and_distinct_profiles(self):
        self.assertEqual([stage_for_level(n).name for n in (1,4,5,9,10,100)],
                         ['Baby','Baby','Juvenile','Juvenile','Adult','Adult'])
        stages=[stage_for_level(n) for n in (1,5,10)]
        for key in ('abdomen_height','leg_span','eye_size','speed','accent'):
            self.assertEqual(len({getattr(stage,key) for stage in stages}),3)

    def test_unlock_and_every_path_survives_restart(self):
        for path in SPECIALIZATIONS:
            with self.subTest(path=path.key), tempfile.TemporaryDirectory() as folder:
                file=Path(folder)/'progress.json'
                write_json(file,{'level':9,'xp':249,'future_metadata':{'keep':True}})
                pet=Progression(file)
                self.assertFalse(pet.select_specialization(path.key))
                self.assertTrue(pet.add_xp(1))
                self.assertEqual((pet.level,pet.xp),(10,0))
                self.assertFalse(pet.select_specialization('unknown'))
                self.assertTrue(pet.select_specialization(path.key))
                self.assertFalse(pet.select_specialization(SPECIALIZATIONS[(SPECIALIZATIONS.index(path)+1)%3].key))
                restored=Progression(file)
                self.assertEqual(restored.specialization,path.key)
                self.assertEqual((restored.level,restored.xp),(10,0))
                self.assertEqual(read_json(file)['future_metadata'],{'keep':True})

    def test_legacy_migration_is_lazy_and_preserves_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            file=Path(folder)/'progress.json'
            legacy={'level':6,'xp':37,'custom':'preserve'}
            write_json(file,legacy)
            before=file.read_bytes()
            pet=Progression(file)
            self.assertIsNone(pet.specialization)
            self.assertEqual(file.read_bytes(),before)
            pet.add_xp(10)
            self.assertEqual(read_json(file),dict(legacy,xp=47))
            write_json(file,dict(legacy,specialization='future_path'))
            pet=Progression(file)
            pet.save()
            self.assertEqual(read_json(file)['specialization'],'future_path')

    def test_failed_selection_does_not_claim_success(self):
        with tempfile.TemporaryDirectory() as folder:
            pet=Progression(Path(folder)/'progress.json')
            pet.level=10
            with patch('progression.write_json',return_value=False):
                self.assertFalse(pet.select_specialization('hunter'))
            self.assertIsNone(pet.specialization)

    def test_stage_progress(self):
        with tempfile.TemporaryDirectory() as folder:
            pet=Progression(Path(folder)/'progress.json')
            self.assertEqual(pet.evolution_progress(),(0,'Juvenile at level 5'))
            pet.level=4;pet.xp=124
            self.assertGreater(pet.evolution_progress()[0],0.99)
            pet.level=5;pet.xp=0
            self.assertEqual(pet.evolution_progress(),(0,'Adult at level 10'))
            pet.level=10
            self.assertEqual(pet.evolution_progress(),(1,'Adult form reached'))

class AnimationTests(unittest.TestCase):
    def test_locomotion_and_sleep_wake_transitions(self):
        pet=CharacterAnimation()
        for state in ('walking','frightened','sleeping'):
            pet.advance(.1,state)
            self.assertEqual(pet.state,state)
            self.assertGreater(pet.weights[state],0)
            self.assertAlmostEqual(sum(pet.weights.values()),1)
        pet.advance(.1,'idle')
        self.assertEqual(pet.state,'waking')
        self.assertTrue(pet.pauses_movement)
        pet.advance(1.3,'idle')
        self.assertEqual(pet.state,'idle')
        self.assertFalse(pet.pauses_movement)

    def test_actions_interruptions_and_deferred_celebration(self):
        pet=CharacterAnimation()
        pet.trigger('eating');pet.advance(.1)
        self.assertEqual(pet.state,'eating')
        pet.advance(.1,'frightened')
        self.assertIsNone(pet.event)
        pet.trigger('celebrating');pet.advance(.1,'sleeping')
        self.assertTrue(pet.pending_celebration)
        pet.advance(.1,'walking')
        self.assertEqual(pet.state,'waking')
        pet.advance(1.3,'walking')
        self.assertEqual(pet.state,'celebrating')
        pet.advance(2.3,'walking')
        self.assertEqual(pet.state,'walking')

    def test_time_based_blends_and_morph_are_continuous(self):
        slow,fast=CharacterAnimation(),CharacterAnimation()
        slow.advance(.6,'walking',10)
        for _ in range(60):fast.advance(.01,'walking',10)
        self.assertAlmostEqual(slow.phase,fast.phase)
        for state in STATES:
            self.assertAlmostEqual(slow.weights[state],fast.weights[state])
        self.assertAlmostEqual(slow.appearance['leg_span'],fast.appearance['leg_span'])
        self.assertGreater(slow.appearance['leg_span'],18)
        self.assertLess(slow.appearance['leg_span'],30)
        before=dict(fast.weights)
        fast.advance(0,'sleeping')
        self.assertEqual(before,fast.weights)
        for bad in (-1,math.inf,math.nan):
            with self.assertRaises(ValueError):fast.advance(bad)

class EvolutionQtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def test_dialog_lock_selection_and_panel_feedback(self):
        from pet_panel import PetPanel, EvolutionDialog
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,LOCALAPPDATA=folder):
            pet=Progression()
            panel=PetPanel();panel.set_progression(pet)
            dialog=EvolutionDialog(pet,panel)
            self.assertTrue(all(not card.isEnabled() for card in dialog.cards.values()))
            dialog.choose('hunter')
            self.assertFalse(dialog.confirm.isEnabled())
            pet.level=10;panel.update_progression()
            self.assertIn('Adult',panel.level_label.text())
            self.assertIn('unlocked',panel.level_feedback.text())
            dialog=EvolutionDialog(pet,panel)
            dialog.cards['hunter'].click()
            self.assertTrue(dialog.confirm.isEnabled())
            self.assertIn('Planned',dialog.detail.text())
            dialog.confirm.click()
            self.assertEqual(pet.specialization,'hunter')
            panel.update_progression()
            self.assertEqual(panel.specialization_button.text(),'Hunter')
            self.assertEqual(Progression().specialization,'hunter')
            panel.close()

    def test_live_animation_hooks_and_overlay_flags(self):
        from main import Spider
        from pet_panel import PetPanel
        from PySide6.QtCore import QPoint, Qt
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,LOCALAPPDATA=folder),patch('main.get_desktop_icons',return_value=[]),patch('main.QCursor.pos',return_value=QPoint(-10000,-10000)):
            spider=Spider();spider.timer.stop()
            panel=PetPanel(spider);spider.pet_panel=panel;panel.set_progression(spider.progression)
            self.assertTrue(spider.windowFlags() & Qt.WindowType.WindowTransparentForInput)
            self.assertTrue(spider.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
            spider._animation_time=0
            panel.feed()
            old=(spider.x,spider.y)
            with patch('main.time.monotonic',return_value=.1):spider.update_spider()
            self.assertEqual(spider.character.state,'eating')
            self.assertEqual(old,(spider.x,spider.y))
            with patch('main.time.monotonic',return_value=2.1):spider.update_spider()
            spider.progression.xp=40
            spider.connect_web({'name':'a','x':50,'y':50})
            spider.connect_web({'name':'b','x':150,'y':150})
            with patch('main.time.monotonic',return_value=2.2):spider.update_spider()
            self.assertEqual(spider.character.state,'celebrating')
            self.assertIn('Level 2',panel.level_feedback.text())
            self.assertEqual(spider.timer.interval(),30)
            spider.character.event=None;spider.rest_frames=30
            with patch('main.time.monotonic',return_value=2.3):spider.update_spider()
            self.assertEqual(spider.timer.interval(),120)
            panel.close();spider.close()

    def test_render_every_stage_and_animation(self):
        from main import Spider
        from PySide6.QtGui import QPixmap,QPainter,QColor
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,LOCALAPPDATA=folder),patch('main.get_desktop_icons',return_value=[]):
            spider=Spider();spider.timer.stop();spider.x=60;spider.y=60
            for level in (1,5,10):
                for state in STATES:
                    with self.subTest(level=level,state=state):
                        spider.progression.level=level
                        spider.character=CharacterAnimation(level)
                        if state in ('waking','eating','celebrating'):
                            spider.character.trigger(state)
                            spider.character.advance(.2,level=level)
                        else:
                            spider.character.advance(.2,state,level)
                        canvas=QPixmap(120,120);canvas.fill(QColor('#1d1b23'))
                        painter=QPainter(canvas)
                        spider.draw_spider(painter);painter.end()
                        self.assertFalse(canvas.isNull())
                        self.assertNotEqual(canvas.toImage().pixelColor(60,60),QColor('#1d1b23'))
            spider.close()

if __name__=='__main__':unittest.main()
