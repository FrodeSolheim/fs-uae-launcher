"""Each game can get its own folder in the screenshots folder. Run from the
repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import os
import tempfile
import unittest
from unittest import mock

from fsgs.amiga.launchhandler import LaunchHandler

GAME = "One Step Beyond (Amiga, WHDLoad, v1.2)"


class ScreenshotsDirTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = temp.name

    def create_handler(self, name=GAME, **config):
        config["screenshots_output_dir"] = self.directory
        paths = mock.Mock(**{"get_state_dir.return_value": self.directory})
        handler = LaunchHandler(None, name, config, paths, self.directory)
        handler.prepare_extra_settings()
        return handler

    def test_one_folder_per_game(self):
        handler = self.create_handler(screenshots_output_game_dirs="1")
        path = os.path.join(self.directory, "One Step Beyond")
        self.assertEqual(path, handler.config["screenshots_output_dir"])
        self.assertTrue(os.path.isdir(path))
        self.assertEqual("onestepbeyond", handler.config["screenshots_output_prefix"])

    def test_a_name_with_a_colon(self):
        self.create_handler("Tex 01: Mefisto (Amiga, ADF)", screenshots_output_game_dirs="1")
        self.assertEqual(["Tex 01 - Mefisto"], os.listdir(self.directory))

    def test_a_configuration_without_a_name(self):
        self.create_handler("", screenshots_output_game_dirs="1")
        self.assertEqual(["FS-UAE"], os.listdir(self.directory))

    def test_same_folder_for_all_games_by_default(self):
        handler = self.create_handler()
        self.assertEqual(self.directory, handler.config["screenshots_output_dir"])
        self.assertEqual([], os.listdir(self.directory))

    def test_only_an_unused_folder_is_removed(self):
        for screenshots, exists in ([], False), (["1.png"], True):
            handler = self.create_handler(screenshots_output_game_dirs="1")
            path = handler.config["screenshots_output_dir"]
            for name in screenshots:
                open(os.path.join(path, name), "w").close()
            handler.temp_dir = os.path.join(self.directory, "missing")
            handler.cleanup()
            self.assertEqual(exists, os.path.isdir(path))


if __name__ == "__main__":
    unittest.main()
