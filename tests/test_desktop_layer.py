"""No real Explorer calls or user saves; native API contract is simulated."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import ctypes
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from PySide6.QtCore import Qt
from state import Settings
from persistence import read_json,write_json
from desktop_layer import WindowsDesktopBackend,GW_HWNDPREV,GWL_EXSTYLE,POSITION_FLAGS,WS_EX_TOPMOST

class ModeSettingsTests(unittest.TestCase):
    def test_default_legacy_invalid_modes_and_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            file=Path(folder)/'settings.json'
            self.assertEqual(Settings.load(file).rendering_mode,'desktop')
            write_json(file,{'animation_speed':85,'web_visible':False,'pet_visible':True,'metadata':'retain'})
            before=file.read_bytes()
            settings=Settings.load(file)
            self.assertEqual(settings.rendering_mode,'desktop')
            self.assertEqual(file.read_bytes(),before)
            settings.rendering_mode='overlay';self.assertTrue(settings.save(file))
            self.assertEqual(Settings.load(file).rendering_mode,'overlay')
            self.assertEqual(read_json(file)['metadata'],'retain')
            for invalid in ('always-on-top',None,{},42):
                write_json(file,{'rendering_mode':invalid})
                self.assertEqual(Settings.load(file).rendering_mode,'desktop')

class FakeShell:
    """Top-to-bottom Z-order; only pet HWND 50 can be repositioned."""
    def __init__(self,host_class='WorkerW'):
        self.order=[10,20,100,101]
        self.classes={10:'Code',20:'Notepad',50:'QtPet',100:host_class,101:'WorkerW'}
        self.views={100:200}
        self.hidden=set()
        self.topmost=set()
        self.calls=[]
    def EnumWindows(self,callback,_):
        for hwnd in self.order:
            if not callback(hwnd,0):break
        return True
    def GetClassNameW(self,hwnd,buffer,count):
        buffer.value=self.classes.get(hwnd,'');return len(buffer.value)
    def FindWindowExW(self,hwnd,after,name,title):
        return self.views.get(hwnd,0) if name=='SHELLDLL_DefView' else 0
    def IsWindowVisible(self,hwnd):return hwnd not in self.hidden
    def IsWindow(self,hwnd):return hwnd in self.classes
    def GetWindow(self,hwnd,relation):
        assert relation==GW_HWNDPREV
        index=self.order.index(hwnd)
        return self.order[index-1] if index else 0
    def style(self,hwnd,index):
        assert index==GWL_EXSTYLE
        return WS_EX_TOPMOST if hwnd in self.topmost else 0
    def SetWindowPos(self,hwnd,after,x,y,width,height,flags):
        assert hwnd==50,'Must never reposition a foreign window'
        assert (x,y,width,height)==(0,0,0,0)
        assert flags==POSITION_FLAGS
        self.calls.append((hwnd,after))
        self.order.remove(hwnd)
        self.topmost.discard(hwnd)
        if after==1:self.order.append(hwnd)
        elif after==0:
            index=next((i for i,window in enumerate(self.order) if window not in self.topmost),len(self.order))
            self.order.insert(index,hwnd)
        else:self.order.insert(self.order.index(after)+1,hwnd)
        return True

def backend_for(shell):
    backend=WindowsDesktopBackend.__new__(WindowsDesktopBackend)
    backend.api=shell;backend.callback_type=lambda fn:fn;backend.get_style=shell.style
    return backend

class NativeLayerTests(unittest.TestCase):
    def test_progman_and_workerw_place_below_apps_above_icons(self):
        for host in ('Progman','WorkerW'):
            shell=FakeShell(host);shell.order.insert(0,50);shell.topmost.add(50)
            layer=backend_for(shell)
            self.assertTrue(layer.place_desktop(50))
            self.assertEqual(shell.order,[10,20,50,100,101])
            self.assertNotIn(50,shell.topmost)
            before=len(shell.calls)
            self.assertTrue(layer.place_desktop(50))
            self.assertEqual(len(shell.calls),before)

    def test_topmost_neighbor_cannot_promote_pet(self):
        shell=FakeShell();shell.order=[10,100,50,101];shell.topmost={10}
        self.assertTrue(backend_for(shell).place_desktop(50))
        self.assertEqual(shell.order,[10,50,100,101])
        self.assertNotIn(50,shell.topmost)
        self.assertEqual(shell.calls,[(50,0)])

    def test_missing_hidden_or_failed_enum_has_no_native_mutations(self):
        for variant in ('missing','hidden','enumeration'):
            shell=FakeShell();shell.order.insert(0,50)
            if variant=='missing':shell.views={}
            elif variant=='hidden':shell.hidden={100}
            else:shell.EnumWindows=lambda *_:False
            self.assertFalse(backend_for(shell).place_desktop(50))
            self.assertEqual(shell.calls,[])

    def test_restart_requeries_handles_and_recovers(self):
        shell=FakeShell();shell.order.insert(0,50);layer=backend_for(shell)
        self.assertTrue(layer.place_desktop(50))
        shell.views={}
        self.assertFalse(layer.place_desktop(50))
        shell.classes[300]='WorkerW';shell.views={300:400};shell.order=[10,20,300,50,101]
        self.assertTrue(layer.place_desktop(50))
        self.assertEqual(shell.order,[10,20,50,300,101])

class BackendBindingTests(unittest.TestCase):
    def test_native_bindings_use_pointer_width_hwnds(self):
        fake=SimpleNamespace(**{key:Mock() for key in ('EnumWindows','GetClassNameW','FindWindowExW','GetWindow','IsWindow','IsWindowVisible','GetWindowLongPtrW','GetWindowLongW','SetWindowPos')})
        with patch('desktop_layer.ctypes.WinDLL',return_value=fake):
            backend=WindowsDesktopBackend()
        from ctypes import wintypes
        self.assertEqual(fake.GetWindow.restype,wintypes.HWND)
        self.assertEqual(backend.get_style.restype,ctypes.c_ssize_t)
        self.assertEqual(fake.SetWindowPos.argtypes[:2],[wintypes.HWND,wintypes.HWND])

class ModeSwitchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,LOCALAPPDATA=self.temp.name);self.env.start()
        with patch('main.get_desktop_icons',return_value=[]):
            from main import Spider
            self.pet=Spider()
        self.pet.timer.stop();self.pet.desktop_layer.timer.stop()
        self.backend=Mock();self.backend.place_desktop.return_value=True
        self.pet.desktop_layer.backend=self.backend
    def tearDown(self):
        self.pet.desktop_layer.stop();self.pet.close();self.env.stop();self.temp.cleanup()
    def test_switching_preserves_geometry_state_and_clickthrough(self):
        pet=self.pet;geometry=pet.geometry();pet.x=123;pet.y=234
        for mode in ('desktop','overlay','desktop','overlay','desktop'):
            pet.settings.rendering_mode=mode;pet.apply_settings()
            self.assertTrue(pet.isVisible())
            self.assertEqual(bool(pet.windowFlags() & Qt.WindowType.WindowStaysOnTopHint),mode=='overlay')
            self.assertTrue(pet.windowFlags() & Qt.WindowType.WindowTransparentForInput)
            self.assertTrue(pet.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
            self.assertEqual(pet.geometry(),geometry)
            self.assertEqual((pet.x,pet.y),(123,234))
        self.assertEqual(Settings.load().rendering_mode,'desktop')
    def test_desktop_fails_closed_then_recovers_without_overlay(self):
        self.backend.place_desktop.return_value=False
        self.pet.apply_settings()
        self.assertFalse(self.pet.isVisible())
        self.assertEqual(self.pet.settings.rendering_mode,'desktop')
        self.assertIn('unavailable',self.pet.desktop_layer.status)
        self.backend.place_desktop.return_value=True
        self.pet.desktop_layer.sync()
        self.assertTrue(self.pet.isVisible())
        self.backend.place_desktop.side_effect=OSError('Shell restarting')
        self.pet.desktop_layer.sync()
        self.assertFalse(self.pet.isVisible())
        self.pet.settings.rendering_mode='overlay';self.pet.apply_settings()
        self.assertTrue(self.pet.isVisible())
    def test_failure_after_show_is_hidden(self):
        self.backend.place_desktop.side_effect=[True,False]
        self.pet.apply_settings()
        self.assertFalse(self.pet.isVisible())
    def test_backend_unavailable_never_enables_overlay_implicitly(self):
        self.pet.desktop_layer.backend=None
        self.pet.apply_settings()
        self.assertFalse(self.pet.isVisible())
        self.assertFalse(self.pet.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        self.pet.settings.rendering_mode='overlay';self.pet.apply_settings()
        self.assertTrue(self.pet.isVisible())

    def test_native_handle_and_geometry_stay_stable_on_repeated_sync(self):
        self.pet.apply_settings()
        hwnd=int(self.pet.winId());geometry=self.pet.geometry()
        for _ in range(20):self.pet.desktop_layer.sync()
        self.assertEqual(int(self.pet.winId()),hwnd)
        self.assertEqual(self.pet.geometry(),geometry)

    def test_hidden_setting_does_not_scan_or_show_and_cleanup_stops_timer(self):
        self.pet.settings.pet_visible=False;self.pet.apply_settings()
        self.backend.place_desktop.assert_not_called()
        self.assertFalse(self.pet.isVisible())
        self.pet.desktop_layer.stop();self.assertFalse(self.pet.desktop_layer.timer.isActive())
    def test_panel_mode_control_and_status(self):
        from pet_panel import PetPanel
        panel=PetPanel(self.pet);self.pet.pet_panel=panel
        panel.mode_combo.setCurrentIndex(panel.mode_combo.findData('overlay'))
        self.assertEqual(self.pet.settings.rendering_mode,'overlay')
        self.assertIn('Overlay',panel.layer_status.text())
        self.backend.place_desktop.return_value=False
        panel.mode_combo.setCurrentIndex(panel.mode_combo.findData('desktop'))
        self.assertIn('unavailable',panel.layer_status.text())
        self.assertFalse(self.pet.isVisible())
        panel.stop_resources();panel.close()

if __name__=='__main__':unittest.main()
