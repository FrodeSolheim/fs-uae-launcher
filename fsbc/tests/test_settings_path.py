"""Tests for where the settings file is found (find_settings_path in
fsbc/settings.py): Settings.ini at the top of the base directory, else in
its Data folder, as FS-UAE 5 finds it. Run from the repository root with:

  python3 -m unittest fsbc.tests.test_settings_path -v
"""

import os
import tempfile
import unittest

from fsbc.settings import find_settings_path


class FindSettingsPathTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = temp.name
        self.data = os.path.join(self.base, "Data")
        self.top = os.path.join(self.base, "Settings.ini")
        self.legacy = os.path.join(self.data, "Settings.ini")

    def make(self, path: str) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="UTF-8") as f:
            f.write("[settings]\n")

    def find(self) -> str:
        return find_settings_path(self.base, self.data)

    def test_only_the_top_one(self) -> None:
        self.make(self.top)
        self.assertEqual(self.find(), self.top)

    def test_only_the_one_in_data(self) -> None:
        self.make(self.legacy)
        self.assertEqual(self.find(), self.legacy)

    def test_the_top_one_before_the_one_in_data(self) -> None:
        self.make(self.top)
        self.make(self.legacy)
        self.assertEqual(self.find(), self.top)

    def test_the_top_one_when_there_is_none(self) -> None:
        self.assertEqual(self.find(), self.top)
        self.assertFalse(os.path.exists(self.top))

    def test_nothing_is_moved(self) -> None:
        self.make(self.legacy)
        self.find()
        self.assertTrue(os.path.exists(self.legacy))
        self.assertFalse(os.path.exists(self.top))


if __name__ == "__main__":
    unittest.main()
