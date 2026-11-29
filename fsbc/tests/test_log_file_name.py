import unittest

from fsbc.init import log_file_name


class LogFileNameTest(unittest.TestCase):
    def test_the_launcher_and_arcade_are_named_as_fs_uae_is(self) -> None:
        self.assertEqual(
            log_file_name("fs-uae-launcher"), "FS-UAE-Launcher.log.txt"
        )
        self.assertEqual(
            log_file_name("fs-uae-arcade"), "FS-UAE-Arcade.log.txt"
        )

    def test_other_applications_keep_their_names(self) -> None:
        self.assertEqual(log_file_name("xdftool"), "xdftool.log.txt")


if __name__ == "__main__":
    unittest.main()
