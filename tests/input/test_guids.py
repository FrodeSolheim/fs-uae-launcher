"""The GUIDs a bundled controller file is looked up by. Run from the repository's root with:

python3 -m unittest discover -s tests/input -v
"""

import unittest
from pathlib import Path

from fsgs.input.inputdevice import guids_to_try

ROOT_DIR = Path(__file__).resolve().parents[2]
INPUT_DIR = ROOT_DIR / "share" / "fs-uae-launcher" / "resources" / "fsgs" / "res" / "input"


class GuidsTestCase(unittest.TestCase):
    def test_a_guid_with_a_crc_is_also_tried_without_it(self) -> None:
        self.assertEqual(
            guids_to_try("030081b85e0400008e02000014010000"),
            ["030081b85e0400008e02000014010000", "030000005e0400008e02000014010000"],
        )

    def test_a_guid_without_a_crc_is_tried_as_it_is(self) -> None:
        self.assertEqual(
            guids_to_try("030000005e0400008e02000014010000"),
            ["030000005e0400008e02000014010000"],
        )

    def test_a_guid_of_another_length_is_tried_as_it_is(self) -> None:
        self.assertEqual(guids_to_try("4300a03b"), ["4300a03b"])

    def test_the_bundled_file_without_the_crc_exists(self) -> None:
        # An Xbox 360 controller as SDL 2.32 reports it on Linux, with the CRC of its name.
        names = guids_to_try("03007b8f5e0400008e02000014010000")
        found = [n for n in names if (INPUT_DIR / "linux" / f"{n}.fs-uae-controller").exists()]
        self.assertEqual(found, ["030000005e0400008e02000014010000"])


if __name__ == "__main__":
    unittest.main()
