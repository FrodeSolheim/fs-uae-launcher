"""The size and position of FS-UAE Arcade's window.

The window opens where it was closed: Qt's description of its geometry is kept
in ArcadeWindow.geometry in the Data folder, unless arcade_remember_window is
0. What Arcade draws is 16:9, so it is shown in the largest 16:9 area of the
window, and an X11 window manager is asked to keep the window 16:9 when it is
resized."""

import ctypes
import ctypes.util
import os

from fsbc import settings
from fsgs.FSGSDirectories import FSGSDirectories
from fsui.qt import QGuiApplication, Qt

ASPECT_RATIO = (16, 9)
WINDOW_FILE_NAME = "ArcadeWindow.geometry"
REMEMBER_WINDOW_SETTING = "arcade_remember_window"
X11_ASPECT_HINT = 1 << 7


def is_enabled():
    return settings.get(REMEMBER_WINDOW_SETTING) != "0"


def get_path():
    return os.path.join(FSGSDirectories.get_data_dir(), WINDOW_FILE_NAME)


def save(widget):
    if not is_enabled():
        return
    path = get_path()
    temp_path = f"{path}.{os.getpid()}.tmp"
    try:
        with open(temp_path, "wb") as f:
            f.write(bytes(widget.saveGeometry()))
        os.replace(temp_path, path)
    except OSError as e:
        print("[ARCADE] Could not save", path, e)
        if os.path.exists(temp_path):
            os.remove(temp_path)


def restore(widget):
    """Gives widget, not shown yet, the geometry saved last, but never the
    full-screen state. Returns False when there is none to restore."""
    if not is_enabled():
        return False
    try:
        with open(get_path(), "rb") as f:
            geometry = f.read()
    except FileNotFoundError:
        return False
    except OSError as e:
        print("[ARCADE] Could not read", get_path(), e)
        return False
    if not widget.restoreGeometry(geometry):
        return False
    widget.setWindowState(widget.windowState() & ~Qt.WindowState.WindowFullScreen)
    return True


def picture_area(width, height):
    """The largest 16:9 area in the middle of a window: x, y, width and
    height."""
    ratio_x, ratio_y = ASPECT_RATIO
    picture_width = min(width, round(height * ratio_x / ratio_y))
    picture_height = min(height, round(width * ratio_y / ratio_x))
    return (
        (width - picture_width) // 2,
        (height - picture_height) // 2,
        picture_width,
        picture_height,
    )


class XSizeHints(ctypes.Structure):
    _fields_ = [
        ("flags", ctypes.c_long),
        ("geometry", ctypes.c_int * 4),
        ("min_size", ctypes.c_int * 2),
        ("max_size", ctypes.c_int * 2),
        ("size_increment", ctypes.c_int * 2),
        ("min_aspect", ctypes.c_int * 2),
        ("max_aspect", ctypes.c_int * 2),
        ("base_size", ctypes.c_int * 2),
        ("win_gravity", ctypes.c_int),
    ]


def keep_aspect_ratio(widget):
    """Qt has no way to ask for a fixed aspect ratio, so the hint is added to
    the ones it has set on the X11 window."""
    if QGuiApplication.platformName() != "xcb":
        return
    library = ctypes.util.find_library("X11")
    if library is None:
        return
    x11 = ctypes.CDLL(library)
    x11.XOpenDisplay.restype = ctypes.c_void_p
    display = ctypes.c_void_p(x11.XOpenDisplay(None))
    if not display:
        return
    window = ctypes.c_ulong(int(widget.winId()))
    hints = XSizeHints()
    supplied = ctypes.c_long()
    x11.XGetWMNormalHints(display, window, ctypes.byref(hints), ctypes.byref(supplied))
    hints.flags |= X11_ASPECT_HINT
    hints.min_aspect[:] = ASPECT_RATIO
    hints.max_aspect[:] = ASPECT_RATIO
    x11.XSetWMNormalHints(display, window, ctypes.byref(hints))
    x11.XCloseDisplay(display)
