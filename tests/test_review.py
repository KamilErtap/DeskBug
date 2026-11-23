"""Review regressions: all saves and Explorer interactions are isolated."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from animation import CharacterAnimation
from persistence import read_json, write_json

class SaveSafetyTests(unittest.TestCase):
    def test_unreadable_saves_are_not_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            file=Path(folder)/'progress.json'
            for original in (b'{broken',b'[]',b'\xff\xfe',b'{"xp": NaN}'):
                with self.subTest(original=original):
                    file.write_bytes(original)
                    with self.assertLogs('deskbug',level='WARNING'):
                        self.assertEqual(read_json(file),{})
                        self.assertFalse(write_json(file,{'level':1,'xp':0}))
                    self.assertEqual(file.read_bytes(),original)
            self.assertEqual(list(Path(folder).glob('*.tmp')),[])

    def test_failed_replace_retains_save_and_cleans_staging(self):
        with tempfile.TemporaryDirectory() as folder:
            file=Path(folder)/'progress.json'
            write_json(file,{'level':10,'xp':42,'metadata':'keep'})
            before=file.read_bytes()
            with patch('pathlib.Path.replace',side_effect=PermissionError('locked')),self.assertLogs('deskbug',level='ERROR'):
                self.assertFalse(write_json(file,{'xp':99}))
            self.assertEqual(file.read_bytes(),before)
            self.assertEqual(list(Path(folder).glob('*.tmp')),[])
            self.assertTrue(write_json(file,{'xp':99}))
            self.assertEqual(read_json(file),{'level':10,'xp':99,'metadata':'keep'})

    def test_bad_payload_cannot_damage_valid_save(self):
        with tempfile.TemporaryDirectory() as folder:
            file=Path(folder)/'settings.json';write_json(file,{'pace':100})
            before=file.read_bytes()
            for value in ({'pace':float('nan')},{'object':object()},[]):
                with self.assertLogs('deskbug',level='ERROR'):
                    self.assertFalse(write_json(file,value))
                self.assertEqual(file.read_bytes(),before)

class AnimationReviewTests(unittest.TestCase):
    def test_late_interrupt_keeps_celebration(self):
        pet=CharacterAnimation();pet.trigger('celebrating');pet.advance(.1)
        pet.advance(10,'frightened')
        self.assertTrue(pet.pending_celebration)
        self.assertEqual(pet.state,'frightened')
        pet.advance(.1,'idle')
        self.assertEqual(pet.state,'celebrating')

    def test_long_run_remains_bounded(self):
        import math
        pet=CharacterAnimation()
        for tick in range(10000):
            pet.advance(.12,('idle','walking','sleeping','frightened')[tick%4],(1,5,10)[tick%3])
        self.assertLess(pet.phase,math.tau*100)
        self.assertEqual(len(pet.weights),7)
        self.assertAlmostEqual(sum(pet.weights.values()),1)
        self.assertTrue(all(0 <= value <= 1 for value in pet.weights.values()))

class DesktopReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,LOCALAPPDATA=self.folder.name);self.env.start()
        self.icons=patch('main.get_desktop_icons',return_value=[]);self.scan=self.icons.start()
        from main import Spider
        self.spider=Spider();self.spider.timer.stop()

    def tearDown(self):
        self.spider.close();self.icons.stop();self.env.stop();self.folder.cleanup()

    def test_125_percent_conversion_and_bad_icons(self):
        screen=SimpleNamespace(devicePixelRatio=lambda:1.25)
        self.scan.return_value=[{'name':'valid','x':125,'y':250},{'name':[], 'x':0,'y':0},{'name':'missing'},None,{'name':'nan','x':float('nan'),'y':0}]
        with patch('main.QApplication.primaryScreen',return_value=screen),self.assertLogs('deskbug',level='WARNING'):
            self.assertTrue(self.spider.load_icons())
        self.assertEqual(self.spider.desktop_icons,[{'name':'valid','x':100,'y':200}])

    def test_scan_failure_and_no_screen_preserve_webs(self):
        a={'name':'a','x':40,'y':40};b={'name':'b','x':80,'y':80}
        self.spider.desktop_icons=[a,b]
        self.spider.connect_web(a);self.spider.connect_web(b)
        self.scan.side_effect=RuntimeError('Explorer restarting')
        with self.assertLogs('deskbug',level='ERROR'):self.spider.refresh_environment()
        self.assertEqual(len(self.spider.web_edges),1)
        with patch('main.QApplication.primaryScreen',return_value=None):
            self.spider.refresh_environment()
            self.assertFalse(self.spider.load_icons())
        self.assertEqual(len(self.spider.web_edges),1)

    def test_invalid_scan_result_retains_anchors(self):
        self.spider.desktop_icons=[{'name':'a','x':40,'y':40}]
        self.scan.return_value=None
        with self.assertLogs('deskbug',level='WARNING'):
            self.assertFalse(self.spider.load_icons())
        self.assertEqual(self.spider.desktop_icons,[{'name':'a','x':40,'y':40}])

    def test_cursor_exactly_on_pet_still_startles(self):
        from PySide6.QtCore import QPoint
        with patch('main.QCursor.pos',return_value=self.spider.mapToGlobal(QPoint(round(self.spider.x),round(self.spider.y)))):
            self.spider.update_spider()
        self.assertGreater(self.spider.scared_frames,0)
        self.assertEqual(self.spider.character.state,'frightened')

    def test_readonly_explorer_api_contract(self):
        import desktop_icons
        item=Mock(spec=['text','rectangle'])
        item.text.return_value='fixture'
        item.rectangle.return_value=SimpleNamespace(left=10,right=30,top=20,bottom=40)
        icons=Mock(spec=['item_count','get_item','handle']);icons.handle=42
        icons.item_count.return_value=2
        icons.get_item.side_effect=[RuntimeError('removed icon'),item]
        view=Mock(spec=['descendants']);view.descendants.return_value=[icons]
        window=Mock(spec=['class_name','descendants']);window.class_name.return_value='WorkerW';window.descendants.return_value=[view]
        desktop=Mock(spec=['windows']);desktop.windows.return_value=[window]
        def convert(handle, pointer):
            self.assertEqual(handle,42)
            pointer._obj.x+=100;pointer._obj.y+=200
            return True
        with patch('desktop_icons.Desktop',return_value=desktop) as factory,patch('desktop_icons.user32',SimpleNamespace(ClientToScreen=convert)),self.assertLogs('deskbug',level='WARNING'):
            self.assertEqual(desktop_icons.get_desktop_icons(),[{'name':'fixture','x':120,'y':230}])
        factory.assert_called_once_with(backend='win32')
        item.rectangle.assert_called_once_with('icon')
        self.assertEqual([call[0] for call in item.mock_calls],['text','rectangle'])
        with patch('desktop_icons.Desktop',return_value=desktop),patch('desktop_icons.user32',SimpleNamespace(ClientToScreen=lambda *_:False)),self.assertLogs('deskbug',level='WARNING'):
            icons.get_item.side_effect=None;icons.get_item.return_value=item
            self.assertEqual(desktop_icons.get_desktop_icons(),[])

    def test_dialog_cleanup_and_animation_ownership(self):
        from pet_panel import PetPanel,EvolutionDialog
        from PySide6.QtCore import QCoreApplication,QEvent
        panel=PetPanel(self.spider);panel.set_progression(self.spider.progression)
        for _ in range(12):
            with patch.object(EvolutionDialog,'exec',return_value=0):panel.open_evolution()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        self.assertEqual(panel.findChildren(EvolutionDialog),[])
        panel.show();self.app.processEvents()
        for _ in range(20):panel.update_bars()
        self.assertEqual(len(panel.bar_animations),3)
        panel.stop_resources()
        self.assertFalse(panel.needs_timer.isActive());self.assertFalse(panel.xp_timer.isActive())
        self.assertTrue(all(animation.state()==animation.State.Stopped for animation in panel.bar_animations.values()))
        panel.close()

class LifecycleReviewTests(unittest.TestCase):
    def test_app_shutdown_with_open_dialog_and_legacy_save(self):
        script = '''
import os
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from pet_panel import PetPanel
from persistence import log
import main
class TimedApplication(QApplication):
 def __init__(self,args):
  super().__init__(args)
  QTimer.singleShot(30,self.exercise)
  QTimer.singleShot(150,self.quit)
 def exercise(self):
  panel=next(w for w in self.allWidgets() if isinstance(w,PetPanel))
  def verify():
   assert not panel.needs_timer.isActive()
   assert not panel.xp_timer.isActive()
   assert not panel.eggs_panel.timer.isActive()
   assert not panel.spider.timer.isActive()
   assert not panel.spider.desktop_layer.timer.isActive()
   assert not log.handlers
   Path(os.environ['LOCALAPPDATA'],'cleanup-ok').write_text('ok')
  self.aboutToQuit.connect(verify)
  panel.feed();panel.open_evolution()
with patch('main.QApplication',TimedApplication),patch('main.get_desktop_icons',return_value=[]):
 assert main.main()==0
'''
        with tempfile.TemporaryDirectory() as folder:
            file=Path(folder)/'DeskBug'/'progress.json'
            write_json(file,{'level':10,'xp':42,'metadata':{'keep':True}})
            env=dict(os.environ,LOCALAPPDATA=folder,QT_QPA_PLATFORM='offscreen')
            result=subprocess.run([sys.executable,'-c',script],env=env,cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertTrue((Path(folder)/'cleanup-ok').exists(),result.stderr)
            self.assertEqual(read_json(file),{'level':10,'xp':42,'metadata':{'keep':True}})
            self.assertIn('shut down cleanly',(file.parent/'deskbug.log').read_text(encoding='utf-8'))

if __name__=='__main__':unittest.main()
