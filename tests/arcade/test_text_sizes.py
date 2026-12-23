"""The text sizes of FS-UAE Arcade follow its window's height. Run from the repository's root
with:

python3 -m unittest discover -s tests/arcade -v
"""

import unittest
from unittest import mock

from arcade.glui import window
from arcade.glui.font import Font
from arcade.glui.notificationrender import NotificationRender
from arcade.glui.render import Render

FONT_NAMES = ["title_font", "subtitle_font", "main_path_font", "list_subtitle_font"]


# Font's own __init__ and set_size are replaced, not __new__: Font inherits __new__ from object,
# and mock.patch cannot restore an inherited __new__, so that Font() fails in every later test.
def init_font(font: Font, _path: object, size: int) -> None:
    font.size = size


def set_font_size(font: Font, size: int) -> None:
    font.size = size


class TextSizesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        patches = [mock.patch.object(Font, name, None) for name in FONT_NAMES]
        patches += [
            mock.patch.object(NotificationRender, "font", None),
            mock.patch.object(window, "liberation_sans_bold_path", "LiberationSans-Bold.ttf"),
            mock.patch.object(Font, "__init__", init_font),
            mock.patch.object(Font, "set_size", set_font_size),
            mock.patch.object(Render, "_instance", mock.Mock()),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    @staticmethod
    def get_text_sizes(display_height: int) -> list[int]:
        Render.get().display_height = display_height
        window.reinit_fonts()
        fonts = [getattr(Font, name) for name in FONT_NAMES]
        return [font.size for font in [*fonts, NotificationRender.font]]

    def test_every_text_grows_with_the_window(self) -> None:
        self.assertEqual(self.get_text_sizes(480), [19, 12, 12, 9, 9])
        self.assertEqual(self.get_text_sizes(1440), [57, 36, 36, 28, 28])


if __name__ == "__main__":
    unittest.main()
