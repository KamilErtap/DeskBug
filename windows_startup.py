"""GUI-thread COM policy; Qt exclusively initializes the process DPI context.

Import before pythoncom/comtypes/pywinauto. This chooses their initialization
policy, not a COM lifetime we must manually balance. It cannot change an
apartment already initialized by a foreign host.
"""
import sys


def configure_gui_com():
    if sys.platform == 'win32':
        sys.coinit_flags = 2  # COINIT_APARTMENTTHREADED (STA), compatible with OLE.
