"""FS-UAE Arcade's text, drawn in a framebuffer of its own the first time it is shown. Skipped
where Qt cannot create an OpenGL context. Run from the repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from OpenGL import GL as gl
from PyQt6.QtGui import QGuiApplication, QOffscreenSurface, QOpenGLContext
from PyQt6.QtOpenGL import QOpenGLFramebufferObject

from arcade.glui.font import BitmapFont

TEXT = "CHOOSE LETTER"
CHARACTER_SIZE = 8


def create_font():
    with mock.patch.object(BitmapFont, "load"):
        bitmap_font = BitmapFont("test_font")
    bitmap_font.texture = mock.Mock(w=CHARACTER_SIZE, h=CHARACTER_SIZE)
    bitmap_font.x = bitmap_font.y = [0] * 256
    bitmap_font.w = [CHARACTER_SIZE] * 256
    bitmap_font.h = CHARACTER_SIZE
    return bitmap_font


class TextFramebufferTest(unittest.TestCase):
    def setUp(self):
        self.application = QGuiApplication.instance() or QGuiApplication([])
        self.context = QOpenGLContext()
        if not self.context.create():
            self.skipTest("no OpenGL context")
        self.surface = QOffscreenSurface()
        self.surface.setFormat(self.context.format())
        self.surface.create()
        if not self.context.makeCurrent(self.surface):
            self.skipTest("no OpenGL context")
        self.addCleanup(self.context.doneCurrent)

    def test_new_text_leaves_the_window_framebuffer_bound(self):
        window = QOpenGLFramebufferObject(64, 64)
        window.bind()
        title_font = create_font()
        for _ in ("drawn in its own framebuffer", "drawn from the cache"):
            title_font.render(TEXT, 0, 0)
            self.assertEqual(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING), window.handle())


if __name__ == "__main__":
    unittest.main()
