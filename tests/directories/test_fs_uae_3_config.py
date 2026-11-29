"""What FS-UAE Launcher passes to FS-UAE 3 in the configuration it writes.

Runs FS-UAE Launcher's startup and the launch's directory step in an
isolated per-user environment (HOME, XDG_CONFIG_HOME, XDG_DATA_HOME in a
temporary directory), then checks the lines of the configuration written
for FS-UAE 3: base_dir only with a chosen base directory or in portable
mode, and the directories FS-UAE 3 has always, as absolute paths. Linux and
macOS only. Run from the repository's root with:

  python3 -m unittest discover -s tests/directories -v
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]

# Runs as a script, so that its folder is FS-UAE Launcher's executable
# directory (where the portable lookup starts).
SCRIPT = """\
import json
import sys

import fsboot
import fsgs

# As FS-UAE Launcher's startup does with --openretro.
fsgs.openretro = fsboot.get("openretro") == "1"
assert fsboot.init_directories() is None
from fsgs.amiga.configwriter import ConfigWriter
from fsgs.amiga.launchhandler import LaunchHandler

handler = LaunchHandler(None, "Test", {}, None, temp_dir=sys.argv[1])
handler.prepare_directories()
lines = ConfigWriter(handler.config).create_fsuae_config()
print("result " + json.dumps(lines))
"""

# The directories FS-UAE 3 has (ROMs as kickstarts_dir).
DIR_KEYS = (
    "kickstarts_dir",
    "configurations_dir",
    "controllers_dir",
    "hard_drives_dir",
    "cdroms_dir",
    "save_states_dir",
    "themes_dir",
    "cache_dir",
    "logs_dir",
    "plugins_dir",
)


@unittest.skipIf(sys.platform == "win32", "needs a per-user environment")
class FSUAE3ConfigTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.data_dir = self.home / ".local/share/FS-UAE"
        self.run_dir = self.root / "run"
        self.run_dir.mkdir()
        self.env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("FS_UAE_BASE_DIR", "OPENRETRO_BASE_DIR")
        }
        self.env.update(
            HOME=str(self.home),
            XDG_CONFIG_HOME=str(self.home / ".config"),
            XDG_DATA_HOME=str(self.home / ".local/share"),
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONPATH=str(ROOT_DIR),
        )

    def written_config(
        self, *args: str, program_dir: Path | None = None
    ) -> dict[str, str]:
        """The configuration written for FS-UAE 3, by key."""
        if program_dir is None:
            program_dir = self.root / "Program"
        program_dir.mkdir(parents=True, exist_ok=True)
        script = program_dir / "launch.py"
        script.write_text(SCRIPT, "UTF-8")
        process = subprocess.run(
            [sys.executable, str(script), str(self.run_dir), *args],
            cwd=self.root,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        (result,) = [
            line[7:]
            for line in process.stdout.splitlines()
            if line.startswith("result ")
        ]
        lines = json.loads(result)
        self.assertEqual(lines[0], "[fs-uae]")
        config = {}
        for line in lines[1:]:
            key, _, value = line.partition(" = ")
            config[key] = value
        return config

    def assert_dirs(self, config: dict[str, str], expected: Path) -> None:
        """The directories FS-UAE 3 has, under the base directory expected,
        with the folder names of a new system."""
        names = {
            "kickstarts_dir": "ROMs",
            "configurations_dir": "Configurations",
            "controllers_dir": "Controllers",
            "hard_drives_dir": "Hard drives",
            "cdroms_dir": "CD-ROMs",
            "save_states_dir": "Save states",
            "themes_dir": "Themes",
            "cache_dir": "Cache",
            "logs_dir": "Logs",
            "plugins_dir": "Plugins",
        }
        self.assertEqual(
            {key: config.get(key) for key in DIR_KEYS},
            {key: str(expected / names[key]) for key in DIR_KEYS},
        )

    def test_data_directory_passes_no_base_dir(self) -> None:
        config = self.written_config()

        self.assertNotIn("base_dir", config)
        self.assert_dirs(config, self.data_dir)

    def test_chosen_base_dir_is_passed(self) -> None:
        chosen = self.root / "Chosen"

        config = self.written_config(f"--base-dir={chosen}")

        self.assertEqual(config["base_dir"], str(chosen))
        self.assert_dirs(config, chosen)

    def test_relative_chosen_base_dir_is_passed_absolute(self) -> None:
        self.env["FS_UAE_BASE_DIR"] = "Chosen"

        config = self.written_config()

        self.assertEqual(config["base_dir"], str(self.root / "Chosen"))
        self.assert_dirs(config, self.root / "Chosen")

    def test_chosen_folder_is_passed_not_its_base_dir(self) -> None:
        # FS-UAE 3 given the folder Paths.ini is in reads the same Paths.ini.
        chosen = self.root / "Chosen"
        chosen.mkdir()
        (chosen / "Paths.ini").write_text(
            "[paths]\nbase_dir = Elsewhere\n", "UTF-8"
        )

        config = self.written_config(f"--base-dir={chosen}")

        self.assertEqual(config["base_dir"], str(chosen))
        self.assert_dirs(config, chosen / "Elsewhere")

    def test_portable_directory_is_passed(self) -> None:
        portable = self.root / "Portable"
        portable.mkdir()
        (portable / "Portable.ini").write_bytes(b"")

        config = self.written_config(program_dir=portable / "Programs")

        self.assertEqual(config["base_dir"], str(portable))
        self.assert_dirs(config, portable)
        self.assertFalse((self.home / ".local").exists())

    def test_openretro_mode_passes_absolute_paths(self) -> None:
        self.env["OPENRETRO_BASE_DIR"] = "Retro"

        config = self.written_config("--openretro")

        retro = self.root / "Retro"
        self.assertEqual(config["base_dir"], str(retro))
        for key in DIR_KEYS:
            with self.subTest(key=key):
                self.assertTrue(config[key].startswith(f"{retro}/"))


if __name__ == "__main__":
    unittest.main()
