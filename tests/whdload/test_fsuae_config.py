"""The configuration the launcher gives FS-UAE for a WHDLoad game
(fsgs.amiga.configwriter), and its quit key. Run from the repository's root with:

  python3 -m unittest discover -s tests/whdload -v
"""

import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from fsgs.amiga import whdload
from fsgs.amiga.configwriter import ConfigWriter


class WHDLoadConfigTest(unittest.TestCase):
    def test_what_the_launcher_has_prepared_the_drive_with_is_left_out(self) -> None:
        # With whdload_args, FS-UAE 5 would prepare the drive itself.
        lines = ConfigWriter(
            {
                "hard_drive_0": "/tmp/fs-uae-x/DH0",
                "whdload_args": "Game.slave PRELOAD",
                "whdload_quit_key": "5A",
                "whdload_version": "18.5",
            }
        ).create_fsuae_config()
        self.assertEqual(
            lines,
            ["[fs-uae]", "hard_drive_0 = /tmp/fs-uae-x/DH0", "whdload_quit_key = 5A"],
        )

    def test_the_quit_key(self) -> None:
        for value, key in (
            ("59", "59"),
            ("5d", "5D"),
            ("$59", "59"),
            ("", ""),
            ("0", ""),
            ("auto", ""),
            ("x", ""),
        ):
            with self.subTest(value), tempfile.TemporaryDirectory() as folder:
                self.assertEqual(whdload.parse_quit_key(value), key)
                path = Path(folder) / "WHDLoad.prefs"
                config = defaultdict(str, {"whdload_quit_key": value})
                whdload.create_prefs_file(config, str(path))
                lines = path.read_text(encoding="ISO-8859-1").splitlines()
                written = [line for line in lines if line.startswith("QuitKey")]
                self.assertEqual(written, [f"QuitKey=${key}"] if key else [])


if __name__ == "__main__":
    unittest.main()
