"""A game's menu offers its newest saved states, and FS-UAE loads the chosen
one. Run from the repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import os
import tempfile
import unittest
from collections import defaultdict
from types import SimpleNamespace
from unittest import mock

from arcade import option
from arcade.glui import gamemenu
from arcade.glui.gamemenu import GameConfigList
from arcade.option import ConfigOption, PlayOption, ResumeOption
from fsgs.FSGSDirectories import FSGSDirectories

GAME = "Lemmings (Amiga, WHDLoad)"
OTHER_VARIANT = "Lemmings (Amiga, ADF)"
CONFIGURATIONS = [("1", "WHDLoad", "db", 4), ("2", "ADF", "db", 4)]
NOON = 1798110000


class ResumeTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = temp.name
        self.menu = mock.Mock()
        self.menu.runner = self.create_runner(OTHER_VARIANT)
        fsgs = SimpleNamespace(netplay=SimpleNamespace(enabled=False))
        patches = [
            mock.patch.object(FSGSDirectories, "get_save_states_dir", return_value=temp.name),
            mock.patch.object(gamemenu, "fsgs", fsgs),
            mock.patch.object(option, "Favorites"),
            mock.patch.object(option.settings, "get", return_value="en"),
            mock.patch.object(
                gamemenu.State,
                "get",
                return_value=SimpleNamespace(current_menu=self.menu, time=1),
            ),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.runner = self.create_runner(GAME)

    @staticmethod
    def create_runner(name):
        return SimpleNamespace(get_name=lambda: name, options=defaultdict(str))

    def save_state(self, game, name, minutes=0):
        directory = os.path.join(self.directory, game)
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, name)
        with open(path, "wb"):
            pass
        os.utime(path, (NOON + 60 * minutes,) * 2)

    def create_list(self):
        item = SimpleNamespace(uuid="", configurations=list(CONFIGURATIONS))
        return GameConfigList(self.runner, item)

    @staticmethod
    def slots(config_list):
        return [item.state_slot for item in config_list.items if isinstance(item, ResumeOption)]

    def activate(self, config_list, index):
        config_list.index = index
        config_list.activate()

    def test_a_game_without_saved_states_is_only_played(self):
        config_list = self.create_list()
        self.assertEqual([], self.slots(config_list))
        self.assertFalse(os.listdir(self.directory))

    def test_the_newest_states_follow_play(self):
        for slot in range(1, 6):
            self.save_state(GAME, f"Saved State {slot}.uss", minutes=slot % 5)
        self.save_state(GAME, "Saved State.uss", minutes=9)
        self.save_state(GAME, "save.adf", minutes=9)
        config_list = self.create_list()
        self.assertEqual([4, 3, 2], self.slots(config_list))
        self.assertIs(PlayOption, type(config_list.items[1]))
        self.assertIsInstance(config_list.items[2], ResumeOption)
        self.assertRegex(config_list.items[2].title, r"^Resume \d+ \w+ \d\d:\d\d$")
        self.assertEqual(1, config_list.index)
        self.assertIsInstance(config_list.items[config_list.variant_index], ConfigOption)

    def test_resume_loads_the_state_and_play_does_not(self):
        self.save_state(GAME, "Saved State 3.uss")
        config_list = self.create_list()
        self.activate(config_list, 2)
        self.assertEqual("3", self.runner.options["load_state"])
        self.activate(config_list, 1)
        self.assertNotIn("load_state", self.runner.options)

    def test_another_variant_has_its_own_states(self):
        self.save_state(GAME, "Saved State 1.uss")
        self.save_state(GAME, "Saved State 2.uss")
        self.save_state(OTHER_VARIANT, "Saved State 7.uss")
        config_list = self.create_list()
        self.activate(config_list, len(config_list.items) - 1)
        self.assertEqual([7], self.slots(config_list))
        self.assertEqual("2", config_list.game_item.configurations[0][0])
        self.assertEqual("ADF", config_list.items[config_list.variant_index].title)
        self.activate(config_list, len(config_list.items) - 1)
        self.assertEqual("1", config_list.game_item.configurations[0][0])


if __name__ == "__main__":
    unittest.main()
