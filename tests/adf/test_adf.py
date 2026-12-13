"""fsgs.amiga.adf's ADFFile reading an OFS floppy image."""

import hashlib
import os
import unittest

from fsgs.amiga.adf import ADFFile


def get_transplant_adf() -> ADFFile:
    return ADFFile(os.path.join(os.path.dirname(__file__), "transplant.adf"))


class ADFFileTest(unittest.TestCase):
    def test_namelist(self):
        adf = get_transplant_adf()
        expected_names = [
            "devs/",
            "devs/system-configuration",
            "l/",
            "l/disk-validator",
            "loader",
            "mainpart",
            "s/",
            "s/startup-sequence",
        ]
        self.assertEqual(sorted(adf.namelist()), expected_names)

    def test_read_startup_sequence(self):
        adf = get_transplant_adf()
        data = adf.read("s/startup-sequence")
        self.assertEqual(data, b"loader\n")

    def test_read_mainpart(self):
        adf = get_transplant_adf()
        data = adf.read("mainpart")
        data_sha1 = hashlib.sha1(data).hexdigest()
        self.assertEqual(data_sha1, "ef467af52c8a886a6bca6ceb7f263fb8cbee2d59")
