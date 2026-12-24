"""Going back while FS-UAE Arcade prepares a game returns to the game's menu.
Run from the repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import unittest
from unittest import mock

from arcade.glui import launchmenu
from arcade.glui.launchmenu import LaunchMenu
from arcade.glui.state import State


class LaunchMenuTestCase(unittest.TestCase):
    def setUp(self):
        self.game_menu = mock.Mock()
        self.runner = mock.Mock(done=False, error="")
        self.set_current_menu = mock.Mock()
        patches = [
            mock.patch.object(launchmenu.Menu, "__init__", self.init_menu),
            mock.patch.object(LaunchMenu, "use_game_center_item", return_value=False),
            mock.patch.object(launchmenu, "GameCenterRunner", return_value=self.runner),
            mock.patch.object(launchmenu, "set_current_menu", self.set_current_menu),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(setattr, State.get(), "history", State.get().history)
        self.menu = LaunchMenu(mock.Mock(), mock.Mock())
        self.games = mock.Mock()
        State.get().history = [
            self.games,
            self.game_menu,
            mock.Mock(),
            self.menu,
        ]
        self.menu.update()

    @staticmethod
    def init_menu(menu):
        menu.items = []
        menu.top = mock.Mock(left=[], right=[])

    def test_it_waits_for_the_preparation_to_end(self):
        self.menu.go_back()
        self.menu.update()
        self.set_current_menu.assert_not_called()

    def test_it_returns_to_the_game_menu_with_a_new_runner(self):
        self.menu.go_back()
        self.runner.done = True
        self.menu.update()
        self.assertEqual([self.games, self.game_menu], State.get().history)
        self.game_menu.renew_runner.assert_called_once_with()
        self.set_current_menu.assert_called_once_with(self.game_menu)
        self.runner.run.assert_not_called()

    def test_a_failed_preparation_can_be_left(self):
        self.runner.error = "LookupError()"
        self.runner.done = True
        self.menu.update()
        self.set_current_menu.assert_not_called()
        self.menu.go_back()
        self.menu.update()
        self.set_current_menu.assert_called_once_with(self.game_menu)


if __name__ == "__main__":
    unittest.main()
