"""The Amiga model of a WHDLoad game whose database entry leads to an A500 or A600: an A1200 when
its slave can't run on a 68000 (fsgs.amiga.whdload.slave_needs_a1200). Run from the repository's
root with:

  python3 -m unittest discover -s tests/whdload -v
"""

import io
import json
import struct
import unittest
from unittest import mock

from fsgs.amiga import valueconfigloader, whdload
from fsgs.amiga.valueconfigloader import ValueConfigLoader

HUNK_HEADER = b"\x00\x00\x03\xf3" + 28 * b"\x00"
SLAVE_SHA1 = "ab" * 20
KICKSTART_CRC = 0x9FF5
CLEAR_MEMORY = 1 << 12
A1200_KICKSTARTS = ["40068.A1200", "40068.A4000"]


def make_slave(kickstarts=(), version=17, flags=CLEAR_MEMORY) -> bytes:
    size = whdload.SLAVE_HEADER.size
    list_size = 4 * len(kickstarts) + 2 if len(kickstarts) > 1 else 0
    kickstart_list = b""
    names = b""
    for name in kickstarts:
        kickstart_list += struct.pack(">HH", KICKSTART_CRC, size + list_size + len(names))
        names += name.encode("ASCII") + b"\0"
    kickstart_list = kickstart_list + b"\0\0" if list_size else b""
    header = whdload.SLAVE_HEADER.pack(
        *(0x70FF4E75, whdload.SLAVE_ID, version, flags, 0x100000, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        size if kickstarts else 0,
        0x80000,
        whdload.SLAVE_KICKSTART_LIST if list_size else KICKSTART_CRC,
    )
    return HUNK_HEADER + header + kickstart_list + names


class SlaveNeedsA1200Test(unittest.TestCase):
    def test_a_slave_without_kickstart_runs_on_a_68000(self) -> None:
        self.assertFalse(whdload.slave_needs_a1200(make_slave()))

    def test_a_slave_with_a_kickstart_1_image_runs_on_a_68000(self) -> None:
        self.assertFalse(whdload.slave_needs_a1200(make_slave(["34005.A500"])))
        self.assertFalse(whdload.slave_needs_a1200(make_slave(["34005.a500", "40068.a1200"])))

    def test_a_slave_that_only_accepts_kickstart_3_images_needs_an_a1200(self) -> None:
        self.assertTrue(whdload.slave_needs_a1200(make_slave(["40068.A1200"])))
        self.assertTrue(whdload.slave_needs_a1200(make_slave(["40063.A600"] + A1200_KICKSTARTS)))

    def test_a_slave_that_requires_a_68020_or_aga_needs_an_a1200(self) -> None:
        for flag in (whdload.SLAVE_NEEDS_68020, whdload.SLAVE_NEEDS_AGA):
            self.assertTrue(whdload.slave_needs_a1200(make_slave(flags=CLEAR_MEMORY | flag)))

    def test_a_slave_older_than_the_kickstart_field_is_not_asked_for_it(self) -> None:
        self.assertFalse(whdload.slave_needs_a1200(make_slave(A1200_KICKSTARTS, version=10)))

    def test_data_that_is_not_a_complete_slave_changes_nothing(self) -> None:
        slave = make_slave(A1200_KICKSTARTS)
        kickstart_list_end = len(HUNK_HEADER) + whdload.SLAVE_HEADER.size + 4
        for data in (b"", b"not a slave", slave[:40], slave[:kickstart_list_end]):
            self.assertFalse(whdload.slave_needs_a1200(data))


class WHDLoadModelTest(unittest.TestCase):
    def load(self, slave, uri="$/Game.lha#/Game/Game.slave", model="", **values) -> dict:
        files = mock.Mock()
        files.find_by_sha1.return_value = uri
        files.open.side_effect = lambda uri: io.BytesIO(slave)
        file_list = [{"name": "Game/Game.Slave", "sha1": SLAVE_SHA1, "size": len(slave)}]
        with (
            mock.patch.object(valueconfigloader.fsgs, "file", files),
            mock.patch.object(ValueConfigLoader, "load_hard_drives"),
            mock.patch.object(ValueConfigLoader, "load_floppies"),
            mock.patch.object(whdload.settings, "get", return_value=model),
        ):
            return ValueConfigLoader().load_values(
                {
                    "platform": "Amiga",
                    "kickstart": "2.0+",
                    "fast_memory": "8192",
                    "whdload_args": "Game.slave PRELOAD",
                    "file_list": json.dumps(file_list),
                    **values,
                }
            )

    def test_a_game_that_needs_an_a1200_gets_one(self) -> None:
        config = self.load(make_slave(A1200_KICKSTARTS), chip_memory="1024+")
        self.assertEqual(config["amiga_model"], "A1200")
        self.assertEqual(config["fast_memory"], "8192")
        self.assertEqual(config["chip_memory"], "")

    def test_a_game_that_runs_on_an_a600_keeps_it(self) -> None:
        self.assertEqual(self.load(make_slave(["34005.A500"]))["amiga_model"], "A600")

    def test_the_model_of_the_database_is_kept_when_it_has_a_68020(self) -> None:
        config = self.load(make_slave(A1200_KICKSTARTS), amiga_model="A4000/040")
        self.assertEqual(config["amiga_model"], "A4000/040")

    def test_a_game_that_is_not_here_keeps_its_model(self) -> None:
        slave = make_slave(A1200_KICKSTARTS)
        for uri in ("", "locker://" + SLAVE_SHA1):
            self.assertEqual(self.load(slave, uri=uri)["amiga_model"], "A600")


if __name__ == "__main__":
    unittest.main()
