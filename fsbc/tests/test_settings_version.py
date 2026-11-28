from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fsbc.settings import Settings


class SettingsVersionTest(TestCase):
    def test_load_settings_with_release_and_development_versions(self):
        cases = (
            ("2.9.9dev", ""),
            ("2.9.10", "window"),
            ("3.2.36-dev.20261126T1656+gb96cb28950", "window"),
        )
        with TemporaryDirectory() as directory:
            path = Path(directory) / "Settings.ini"
            for version, expected_mode in cases:
                with self.subTest(version=version):
                    path.write_text(
                        f"[settings]\nfullscreen_mode = window\n"
                        f"[launcher]\nversion = {version}\n",
                        encoding="utf-8",
                    )
                    settings = Settings(path=str(path))
                    settings.verbose = False
                    output = StringIO()
                    with redirect_stdout(output), redirect_stderr(output):
                        settings.load()
                    self.assertNotIn(
                        "Error fixing settings", output.getvalue()
                    )
                    self.assertEqual(
                        settings.get("fullscreen_mode"), expected_mode
                    )
