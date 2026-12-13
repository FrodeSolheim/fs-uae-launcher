import os
import unittest

import fspy.zipfile

ZIPFILE_DIR = os.path.join(os.path.dirname(__file__), "zipfile")


class ZipFileTest(unittest.TestCase):
    def check(self, name):
        zf = fspy.zipfile.ZipFile(os.path.join(ZIPFILE_DIR, name), "r")
        try:
            self.assertEqual(zf.namelist(), ["F\xf8rde"])
            zf.read("F\xf8rde")
            with self.assertRaises(KeyError):
                zf.read("Forde")
            zf.getinfo("F\xf8rde")
        finally:
            zf.close()

    def test_latin1_name(self):
        self.check("iso-8859-1.zip")

    def test_utf8_name(self):
        self.check("utf-8.zip")
