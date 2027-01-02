"""Configuration keys renamed in 3.3.0 (x_whdload_args, x_whdload_version):
a loaded configuration's old keys get the new names. Run from the
repository's root with:

  python3 -m unittest discover -s tests/config -v
"""

import unittest

from launcher.launcher_config import rename_old_keys


class RenamedKeysTest(unittest.TestCase):
    def test_old_keys_get_the_new_names(self) -> None:
        config = {
            "x_whdload_args": "Game.slave PRELOAD",
            "x_whdload_version": "18.5",
            "amiga_model": "A1200",
        }
        rename_old_keys(config)
        self.assertEqual(
            config,
            {
                "whdload_args": "Game.slave PRELOAD",
                "whdload_version": "18.5",
                "amiga_model": "A1200",
            },
        )

    def test_the_new_name_wins_and_the_old_one_is_dropped(self) -> None:
        config = {"x_whdload_version": "18.5", "whdload_version": "19.2"}
        rename_old_keys(config)
        self.assertEqual(config, {"whdload_version": "19.2"})

    def test_an_empty_new_key_takes_the_old_value(self) -> None:
        config = {"x_whdload_version": "18.5", "whdload_version": ""}
        rename_old_keys(config)
        self.assertEqual(config, {"whdload_version": "18.5"})

    def test_an_empty_old_key_is_dropped(self) -> None:
        config = {"x_whdload_args": ""}
        rename_old_keys(config)
        self.assertEqual(config, {})

    def test_graphics_memory_is_renamed_to_graphics_card_memory(self) -> None:
        config = {"graphics_memory": "16384"}
        rename_old_keys(config)
        self.assertEqual(config, {"graphics_card_memory": "16384"})

    def test_graphics_card_memory_wins_over_graphics_memory(self) -> None:
        config = {"graphics_memory": "16384", "graphics_card_memory": "32768"}
        rename_old_keys(config)
        self.assertEqual(config, {"graphics_card_memory": "32768"})


if __name__ == "__main__":
    unittest.main()
