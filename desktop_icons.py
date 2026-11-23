
import ctypes
from ctypes import wintypes

from windows_startup import configure_gui_com

configure_gui_com()


def Desktop(*args, **kwargs):
    """Lazy factory: let QApplication initialize OLE and DPI before pywinauto.

    Keep this narrow factory patchable for existing read-only Explorer tests.
    Never import pywinauto at module scope: its import changes process DPI.
    """
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QThread
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        raise RuntimeError('Create QApplication before inspecting desktop icons')
    if QThread.currentThread() != app.thread():
        raise RuntimeError('Desktop icon integration must run on the Qt GUI thread')
    from pywinauto import Desktop as NativeDesktop
    return NativeDesktop(*args, **kwargs)

from persistence import log


class POINT(ctypes.Structure):
    _fields_ = [
        ("x", wintypes.LONG),
        ("y", wintypes.LONG)
    ]


user32 = ctypes.windll.user32

user32.ClientToScreen.argtypes = [
    wintypes.HWND,
    ctypes.POINTER(POINT)
]
user32.ClientToScreen.restype = wintypes.BOOL


def get_desktop_icons():
    icons = []
    desktop = Desktop(backend="win32")

    for window in desktop.windows():
        try:
            if window.class_name() not in ("Progman", "WorkerW"):
                continue

            views = window.descendants(
                class_name="SHELLDLL_DefView"
            )

            for view in views:
                lists = view.descendants(
                    class_name="SysListView32"
                )

                for icon_list in lists:
                    count = icon_list.item_count()

                    log.debug("Desktop list contains %s icons", count)

                    for index in range(count):
                        try:
                            item = icon_list.get_item(index)
                            name = item.text()

                            if not name:
                                continue

                            # Ikonun kendi kontrolundeki konumu
                            rect = item.rectangle("icon")

                            center_x = (
                                rect.left + rect.right
                            ) // 2

                            center_y = (
                                rect.top + rect.bottom
                            ) // 2

                            # Ekran koordinatina cevir
                            point = POINT(center_x, center_y)

                            success = user32.ClientToScreen(
                                icon_list.handle,
                                ctypes.byref(point)
                            )

                            if not success:
                                log.warning("ClientToScreen failed for desktop icon")
                                continue

                            icons.append({
                                "name": name,
                                "x": point.x,
                                "y": point.y
                            })

                        except Exception as error:
                            log.warning("Unable to inspect icon %s", index, exc_info=True)

        except Exception as error:
            log.warning("Unable to inspect desktop window", exc_info=True)

    return icons


if __name__ == "__main__":
    import sys
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    icons = get_desktop_icons()

    print("\nMASAUSTU IKONLARI")
    print("-" * 35)

    for icon in icons:
        print(
            f"{icon['name']} -> "
            f"X: {icon['x']}, "
            f"Y: {icon['y']}"
        )

    print("-" * 35)
    print(f"Toplam {len(icons)} ikon bulundu.")
