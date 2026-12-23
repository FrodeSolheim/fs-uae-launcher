"""FS-UAE Arcade's error dialog, shown when opening a game menu fails: it is
drawn by the main loop, which goes on, and BACK closes it. Run from the
repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import unittest
from unittest import mock

from arcade.glui import errordialog, window
from arcade.glui.errordialog import ErrorDialog, show_exception
from arcade.glui.state import State

MESSAGE = "No such file: GNius_v1.1_0895.lha"


class ErrorDialogTestCase(unittest.TestCase):
    def setUp(self):
        patches = [
            mock.patch.object(errordialog, "Font"),
            mock.patch.object(window, "find_font_path_or_stream"),
            mock.patch.object(window, "main_loop_iteration", side_effect=AssertionError),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(setattr, State.get(), "dialog", None)
        try:
            raise FileNotFoundError(MESSAGE)
        except FileNotFoundError:
            show_exception()

    def test_it_returns_with_the_dialog_shown(self):
        self.assertIsInstance(State.get().dialog, ErrorDialog)
        self.assertEqual(MESSAGE, str(State.get().dialog.message))

    def test_back_closes_it(self):
        window.default_input_func("BACK")
        self.assertIsNone(State.get().dialog)

    def test_other_buttons_do_nothing_while_it_is_shown(self):
        with mock.patch.object(State.get(), "navigatable") as navigatable:
            for button in ("LEFT", "RIGHT", "UP", "DOWN", "PRIMARY"):
                window.default_input_func(button)
        self.assertEqual([], navigatable.mock_calls)
        self.assertIsInstance(State.get().dialog, ErrorDialog)


if __name__ == "__main__":
    unittest.main()
