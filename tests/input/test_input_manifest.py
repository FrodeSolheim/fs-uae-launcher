"""The built-in input configs listed in res/input/manifest.txt, found in a resource zip as the
downloads have them (Resources/fsgs.zip). Run from the repository's root with:

  python3 -m unittest discover -s tests/input -v
"""

import os
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

from fsgs.input.inputdevice import manifest_config_paths

ROOT_DIR = Path(__file__).resolve().parents[2]
FSGS_DIR = ROOT_DIR / "share" / "fs-uae-launcher" / "resources" / "fsgs"


class ManifestTestCase(unittest.TestCase):
    def test_paths_without_a_leading_dot_folder(self) -> None:
        configs = manifest_config_paths(
            b"./keyboard.conf\n./common/gamepad.ini\n\n./linux/x.fs-uae-controller\n"
        )
        self.assertEqual(
            configs,
            {
                "keyboard": "fsgs:res/input/keyboard.conf",
                "gamepad": "fsgs:res/input/common/gamepad.ini",
                "common_gamepad": "fsgs:res/input/common/gamepad.ini",
            },
        )

    def test_every_config_is_found_in_a_resource_zip(self) -> None:
        manifest = (FSGS_DIR / "res" / "input" / "manifest.txt").read_bytes()
        configs = manifest_config_paths(manifest)
        self.assertIn("keyboard", configs)
        self.assertIn("default_keyboard", configs)
        with tempfile.TemporaryDirectory() as temp_dir:
            # As build/__main__.py makes Resources/fsgs.zip for the downloads.
            archive = shutil.make_archive(os.path.join(temp_dir, "fsgs"), "zip", FSGS_DIR)
            with zipfile.ZipFile(archive) as zip_file:
                names = set(zip_file.namelist())
        missing = [path for path in configs.values() if path.split(":", 1)[1] not in names]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
