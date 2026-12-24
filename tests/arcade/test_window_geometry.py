"""FS-UAE Arcade's window opens where it was closed and shows a 16:9 picture.
Run from the repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from arcade.ui import geometry
from arcade.ui.event import Event
from fsui.qt import QEvent, Qt


class PictureAreaTestCase(unittest.TestCase):
    def test_the_picture_is_16_9_and_centered(self):
        for size, area in (
            ((960, 540), (0, 0, 960, 540)),
            ((960, 840), (0, 150, 960, 540)),
            ((1920, 540), (480, 0, 960, 540)),
            ((1920, 1200), (0, 60, 1920, 1080)),
        ):
            self.assertEqual(area, geometry.picture_area(*size))

    def test_the_mouse_position_is_relative_to_the_picture(self):
        area = geometry.picture_area(960, 840)
        for position, expected in (
            ((0, 150), (0, 1080)),
            ((480, 420), (960, 540)),
            ((960, 690), (1920, 0)),
        ):
            point = SimpleNamespace(x=lambda x=position[0]: x, y=lambda y=position[1]: y)
            event = mock.Mock(
                **{
                    "type.return_value": QEvent.Type.MouseMove,
                    "position.return_value": point,
                    "pos.return_value": point,
                }
            )
            self.assertEqual(expected, Event.create_mouse_event(event, area)["pos"])


class FakeWindow:
    """A QWidget needs a QApplication, which other tests can't share."""

    def __init__(self, geometry=b"", state=Qt.WindowState.WindowNoState):
        self.geometry = geometry
        self.state = state

    def saveGeometry(self):
        return self.geometry

    def restoreGeometry(self, geometry):
        self.geometry = geometry
        return bool(geometry)

    def windowState(self):
        return self.state

    def setWindowState(self, state):
        self.state = state


class WindowGeometryTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = os.path.join(temp.name, geometry.WINDOW_FILE_NAME)
        self.settings = {}
        for target, name, value in (
            (geometry, "get_path", lambda: self.path),
            (geometry.settings, "get", lambda key: self.settings.get(key, "")),
        ):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_the_window_opens_where_it_was_closed(self):
        geometry.save(FakeWindow(b"40,50 640x360"))
        window = FakeWindow()
        self.assertTrue(geometry.restore(window))
        self.assertEqual(b"40,50 640x360", window.geometry)

    def test_only_full_screen_is_not_restored(self):
        maximized = Qt.WindowState.WindowMaximized
        geometry.save(FakeWindow(b"40,50 640x360"))
        window = FakeWindow(state=maximized | Qt.WindowState.WindowFullScreen)
        self.assertTrue(geometry.restore(window))
        self.assertEqual(maximized, window.state)

    def test_nothing_to_restore(self):
        self.assertFalse(geometry.restore(FakeWindow()))
        with open(self.path, "wb"):
            pass
        self.assertFalse(geometry.restore(FakeWindow()))

    def test_turned_off(self):
        geometry.save(FakeWindow(b"40,50 640x360"))
        self.settings[geometry.REMEMBER_WINDOW_SETTING] = "0"
        self.assertFalse(geometry.restore(FakeWindow()))
        os.remove(self.path)
        geometry.save(FakeWindow(b"40,50 640x360"))
        self.assertFalse(os.path.exists(self.path))


if __name__ == "__main__":
    unittest.main()
