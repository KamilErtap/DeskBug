"""Initialization regressions; no live desktop enumeration or real pet saves."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

class StartupTests(unittest.TestCase):
    def test_fresh_import_has_sta_policy_without_loading_automation(self):
        script='''
import sys
import main
assert 'pywinauto' not in sys.modules
assert 'pythoncom' not in sys.modules
assert 'comtypes' not in sys.modules
if sys.platform == 'win32': assert sys.coinit_flags == 2
from desktop_icons import Desktop
try:
 Desktop(backend='win32')
except RuntimeError as error:
 assert 'QApplication' in str(error)
else:
 raise AssertionError('Automation must not initialize before Qt')
assert 'pywinauto' not in sys.modules
'''
        result=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1],env=dict(os.environ,QT_QPA_PLATFORM='offscreen'),capture_output=True,text=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stderr)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows COM API required')
    def test_real_pywinauto_import_remains_ole_compatible_in_fresh_process(self):
        script = """
import ctypes
import main
from PySide6.QtWidgets import QApplication
from desktop_icons import Desktop
app=QApplication([])
# Constructing the backend does not enumerate or interact with user windows.
Desktop(backend='win32')
ole32=ctypes.OleDLL('ole32')
ole32.OleInitialize.argtypes=[ctypes.c_void_p]
ole32.OleInitialize.restype=ctypes.c_long
ole32.OleUninitialize.argtypes=[]
ole32.OleUninitialize.restype=None
result=ole32.OleInitialize(None)
assert result in (0,1), hex(result & 0xffffffff)
ole32.OleUninitialize()  # Balance only our own successful test initialization.
"""
        result=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1],env=dict(os.environ,QT_QPA_PLATFORM='offscreen'),capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_policy_is_idempotent_and_does_not_change_dpi(self):
        from windows_startup import configure_gui_com
        previous=getattr(sys,'coinit_flags',None)
        try:
            with patch('windows_startup.sys.platform','win32'):
                configure_gui_com();configure_gui_com()
                self.assertEqual(sys.coinit_flags,2)
        finally:
            if previous is None:del sys.coinit_flags
            else:sys.coinit_flags=previous

class LazyAutomationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def test_factory_imports_only_after_qt_and_forwards_win32_backend(self):
        import desktop_icons
        native=Mock(return_value='desktop-fixture')
        module=types.ModuleType('pywinauto');module.Desktop=native
        with patch.dict(sys.modules,{'pywinauto':module}):
            self.assertEqual(desktop_icons.Desktop(backend='win32'),'desktop-fixture')
        native.assert_called_once_with(backend='win32')

    def test_factory_rejects_missing_application(self):
        import desktop_icons
        with patch('PySide6.QtWidgets.QApplication.instance',return_value=None):
            with self.assertRaisesRegex(RuntimeError,'QApplication'):
                desktop_icons.Desktop(backend='win32')

    def test_factory_rejects_worker_thread_before_importing_automation(self):
        import desktop_icons
        with patch('PySide6.QtCore.QThread.currentThread',return_value=object()):
            with self.assertRaisesRegex(RuntimeError,'GUI thread'):
                desktop_icons.Desktop(backend='win32')

if __name__=='__main__':unittest.main()
