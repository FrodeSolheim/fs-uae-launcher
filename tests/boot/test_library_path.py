"""FS-UAE Launcher undoes PyInstaller's change to LD_LIBRARY_PATH.

PyInstaller's bootloader puts its library folder first in LD_LIBRARY_PATH
(Linux), saving the old value, if any, in LD_LIBRARY_PATH_ORIG. The
launcher restores the old value at startup, so that the programs it starts
do not use its libraries. Run from the repository's root with:

  python3 -m unittest discover -s tests/boot -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import fsboot  # noqa: E402


class LibraryPathTestCase(unittest.TestCase):
    def test_old_value_is_restored(self) -> None:
        env = {
            "LD_LIBRARY_PATH": "/app/_internal:/opt/lib",
            "LD_LIBRARY_PATH_ORIG": "/opt/lib",
            "HOME": "/home/user",
        }
        fsboot.restore_library_path(env)
        self.assertEqual(
            env, {"LD_LIBRARY_PATH": "/opt/lib", "HOME": "/home/user"}
        )

    def test_empty_old_value_is_restored(self) -> None:
        env = {
            "LD_LIBRARY_PATH": "/app/_internal:",
            "LD_LIBRARY_PATH_ORIG": "",
        }
        fsboot.restore_library_path(env)
        self.assertEqual(env, {"LD_LIBRARY_PATH": ""})

    def test_removed_without_old_value(self) -> None:
        env = {"LD_LIBRARY_PATH": "/app/_internal", "HOME": "/home/user"}
        fsboot.restore_library_path(env)
        self.assertEqual(env, {"HOME": "/home/user"})

    def test_unset_stays_unset(self) -> None:
        env = {"HOME": "/home/user"}
        fsboot.restore_library_path(env)
        self.assertEqual(env, {"HOME": "/home/user"})


if __name__ == "__main__":
    unittest.main()
