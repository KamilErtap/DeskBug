"""Own-window-only desktop Z-order management. Never reparents into Explorer.

Explorer's icon view is commonly a child of Progman or WorkerW. Discover the
visible host each time, then put our non-topmost tool immediately above it.
No shell messages, icon mutations, foreign style changes or injected code.
"""
import ctypes
from ctypes import wintypes
import sys
from PySide6.QtCore import QObject, QTimer, Qt
from PySide6.QtGui import QGuiApplication
from persistence import log

GW_HWNDPREV = 3
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
HWND_BOTTOM, HWND_TOP = 1, 0
POSITION_FLAGS = 0x0001 | 0x0002 | 0x0010 | 0x0200  # NOSIZE, NOMOVE, NOACTIVATE, NOOWNERZORDER

class WindowsDesktopBackend:
    def __init__(self):
        self.api = ctypes.WinDLL('user32', use_last_error=True)
        self.callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        self.api.EnumWindows.argtypes = [self.callback_type, wintypes.LPARAM]
        self.api.EnumWindows.restype = wintypes.BOOL
        self.api.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.api.GetClassNameW.restype = ctypes.c_int
        self.api.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
        self.api.FindWindowExW.restype = wintypes.HWND
        self.api.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
        self.api.GetWindow.restype = wintypes.HWND
        for name in ('IsWindow', 'IsWindowVisible'):
            method = getattr(self.api, name)
            method.argtypes = [wintypes.HWND]
            method.restype = wintypes.BOOL
        self.get_style = getattr(self.api, 'GetWindowLongPtrW', self.api.GetWindowLongW)
        self.get_style.argtypes = [wintypes.HWND, ctypes.c_int]
        self.get_style.restype = ctypes.c_ssize_t
        self.api.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        self.api.SetWindowPos.restype = wintypes.BOOL

    def desktop_host(self):
        hosts = []
        @self.callback_type
        def visit(hwnd, _):
            name = ctypes.create_unicode_buffer(256)
            self.api.GetClassNameW(hwnd, name, len(name))
            if name.value in ('Progman', 'WorkerW') and self.api.IsWindowVisible(hwnd):
                view = self.api.FindWindowExW(hwnd, None, 'SHELLDLL_DefView', None)
                if view and self.api.IsWindowVisible(view):
                    hosts.append(hwnd)
            return True
        if not self.api.EnumWindows(visit, 0):
            return None
        return hosts[0] if hosts else None

    def _position(self, hwnd, after):
        if not self.api.SetWindowPos(hwnd, after, 0, 0, 0, 0, POSITION_FLAGS):
            raise ctypes.WinError(ctypes.get_last_error())

    def place_desktop(self, hwnd):
        host = self.desktop_host()
        if not host or not self.api.IsWindow(host) or not self.api.IsWindow(hwnd):
            return False
        # Explicitly remove the native topmost state; Qt flags alone are not
        # sufficient after switching modes or native window recreation.
        if self.get_style(hwnd, GWL_EXSTYLE) & WS_EX_TOPMOST:
            self._position(hwnd, HWND_BOTTOM)
        above = self.api.GetWindow(host, GW_HWNDPREV)
        if above != hwnd:
            # Inserting after a topmost window would make our window topmost.
            after = HWND_TOP if not above or self.get_style(above, GWL_EXSTYLE) & WS_EX_TOPMOST else above
            self._position(hwnd, after)
        # Explorer can restart or reorder while the calls above execute.
        return bool(self.api.IsWindow(host) and self.api.GetWindow(host, GW_HWNDPREV) == hwnd)


def default_backend():
    # Never invoke native shell APIs for tests/offscreen or other Qt backends.
    if sys.platform == 'win32' and QGuiApplication.platformName() == 'windows':
        try:
            return WindowsDesktopBackend()
        except (OSError, AttributeError):
            log.exception('Native desktop layering unavailable')
    return None

class DesktopLayer(QObject):
    def __init__(self, widget, backend=None):
        super().__init__(widget)
        self.widget = widget
        self.backend = backend
        self.mode = None
        self.status = ''
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.sync)
        self.timer.start()

    def sync(self):
        previous_status = self.status
        widget = self.widget
        mode = widget.settings.rendering_mode
        if self.mode != mode:
            widget.hide()
            widget.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, mode == 'overlay')
            self.mode = mode
        if not widget.settings.pet_visible:
            widget.hide()
            self.status_key='layer.hidden'
            self.status = 'Your pet is hidden. Simulation continues.'
        elif mode == 'overlay':
            if not widget.isVisible():
                widget.show()
            self.status_key='layer.overlay'
            self.status = 'Overlay · visible above application windows.'
        else:
            try:
                # Probe before showing; never expose a desktop-mode window when
                # the native shell is unavailable. Re-query after show because
                # Qt can change the Z-order while mapping a top-level window.
                if self.backend is None or not self.backend.place_desktop(int(widget.winId())):
                    raise RuntimeError('Desktop layer unavailable')
                if not widget.isVisible():
                    widget.show()
                if not self.backend.place_desktop(int(widget.winId())):
                    raise RuntimeError('Desktop layer changed during placement')
                self.status_key='layer.desktop'
                self.status = 'Desktop · application windows cover your pet.'
            except (OSError, RuntimeError):
                widget.hide()
                self.status_key='layer.wait'
                self.status = 'Desktop unavailable · waiting for Explorer. Overlay is optional.'
        if previous_status != self.status:
            log.info('Rendering layer: %s', self.status)
        panel = getattr(widget, 'pet_panel', None)
        if panel is not None and hasattr(panel, 'layer_status'):
            panel.i18n.set_text(panel.layer_status,self.status_key)

    def stop(self):
        self.timer.stop()
        self.widget.hide()
