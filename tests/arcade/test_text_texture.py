import unittest
from unittest import mock

from arcade.glui import render
from arcade.glui.render import Render


class TextTextureTestCase(unittest.TestCase):
    def test_the_texture_of_a_text_is_not_repeated_past_its_edges(self) -> None:
        gl = mock.Mock()
        instance = Render("DO_NOT_INSTANTIATE")
        instance.unused_texture_list = [1]
        instance.ortho_pscalex = instance.ortho_pscaley = 1.0
        with (
            mock.patch.object(render, "gl", gl),
            mock.patch.object(render, "fs_emu_blending"),
            mock.patch.object(render, "fs_emu_texturing"),
            mock.patch.object(render.TextRenderer, "render_text", return_value=(b"", (8, 4))),
            mock.patch.object(Render, "get", return_value=instance),
        ):
            instance.text("\u00c9ducatif", mock.Mock(size=22), 0, 0)
        for axis in [gl.GL_TEXTURE_WRAP_S, gl.GL_TEXTURE_WRAP_T]:
            gl.glTexParameteri.assert_any_call(gl.GL_TEXTURE_2D, axis, gl.GL_CLAMP_TO_EDGE)


if __name__ == "__main__":
    unittest.main()
