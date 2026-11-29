"""The lookup FS-UAE Launcher gives fs-uae-device-helper, and its failures.

The device helper (FS-UAE 3's, which lists and watches input devices)
takes no base_dir option, so FS-UAE Launcher gives it the lookup it gives
FS-UAE 3 through FS_UAE_BASE_DIR: the folder Paths.ini is in when FS-UAE
Launcher runs with a chosen base directory or in portable mode, and nothing
otherwise. A helper that fails is reported with its exit code and error.

Runs FS-UAE Launcher's startup and its device listings in an isolated
per-user environment (HOME and the XDG directories in a temporary
directory), with a stand-in helper in plugins_dir that prints the
FS_UAE_BASE_DIR it was given. Linux only (the stand-in is a script). Run
from the repository's root with:

  python3 -m unittest tests.directories.test_device_helper -v
"""

import os
import platform
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
ARCH_NAMES = {
    "x86_64": "x86-64",
    "amd64": "x86-64",
    "aarch64": "ARM64",
    "arm64": "ARM64",
}

# Runs as a script, so that its folder is FS-UAE Launcher's executable
# directory (where the portable lookup starts).
SCRIPT = """\
import fsboot

assert fsboot.init_directories() is None
from fsgs.input.enumeratehelper import EnumerateHelper
from launcher.devicemanager import DeviceManager

DeviceManager.init_fsuae()
EnumerateHelper().init_fsuae()
"""

# Prints the FS_UAE_BASE_DIR it was given as a device line, or fails.
STAND_IN = f"""#!{sys.executable}
import os, sys
print("# FS-UAE Device Helper (stand-in)")
if os.environ.get("STAND_IN_FAILS"):
    print("FS-UAE cannot start: the stand-in's error", file=sys.stderr)
    sys.exit(1)
value = os.environ.get("FS_UAE_BASE_DIR")
print("K: base " + ("(none)" if value is None else value))
print("# End")
"""


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux only")
class DeviceHelperTestCase(unittest.TestCase):
    def setUp(self) -> None:
        arch = ARCH_NAMES.get(platform.machine().lower())
        if arch is None:
            self.skipTest(f"no plugin folder for {platform.machine()}")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.data_dir = self.home / ".local/share/FS-UAE"
        self.plugins_dir = self.root / "Plugins"
        helper = self.plugins_dir / "FS-UAE/Linux" / arch
        helper = helper / "fs-uae-device-helper"
        helper.parent.mkdir(parents=True)
        helper.write_text(STAND_IN, "UTF-8")
        helper.chmod(0o755)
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
            QT_QPA_PLATFORM="offscreen",
        )

    def write_paths_ini(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "Paths.ini").write_text(
            f"[paths]\nbase_dir = .\nplugins_dir = {self.plugins_dir}\n",
            "UTF-8",
        )

    def list_devices(self, *args: str, program_dir: Path | None = None) -> str:
        """FS-UAE Launcher's output (stdout and stderr) after listing the
        devices twice, as the launch and the input settings do."""
        if program_dir is None:
            program_dir = self.root / "Program"
        program_dir.mkdir(parents=True, exist_ok=True)
        script = program_dir / "devices.py"
        script.write_text(SCRIPT, "UTF-8")
        process = subprocess.run(
            [sys.executable, str(script), *args],
            cwd=self.root,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=60,
        )
        self.assertEqual(process.returncode, 0, process.stdout)
        return process.stdout

    def assert_helper_base_dir(self, output: str, expected: str) -> None:
        # Once for each listing.
        self.assertEqual(output.count(f"K: base {expected}"), 2, output)

    def test_per_user_mode_gives_no_base_directory(self) -> None:
        self.write_paths_ini(self.data_dir)
        # Empty is not set, for FS-UAE Launcher as for FS-UAE 3.
        self.env["FS_UAE_BASE_DIR"] = ""

        output = self.list_devices()

        self.assert_helper_base_dir(output, "(none)")

    def test_a_chosen_base_directory_is_given(self) -> None:
        chosen = self.root / "Chosen"
        self.write_paths_ini(chosen)

        output = self.list_devices(f"--base-dir={chosen}")

        self.assert_helper_base_dir(output, str(chosen))
        self.assertFalse(self.data_dir.exists())

    def test_the_portable_directory_is_given(self) -> None:
        portable = self.root / "Portable"
        self.write_paths_ini(portable)
        (portable / "Portable.ini").write_bytes(b"")

        output = self.list_devices(program_dir=portable / "Program")

        self.assert_helper_base_dir(output, str(portable))
        self.assertFalse(self.data_dir.exists())

    def test_a_failing_helper_is_reported(self) -> None:
        self.write_paths_ini(self.data_dir)
        self.env["STAND_IN_FAILS"] = "1"

        output = self.list_devices()

        report = "fs-uae-device-helper --list failed (exit code 1)"
        self.assertEqual(output.count(report), 2, output)
        self.assertEqual(
            output.count("FS-UAE cannot start: the stand-in's error"),
            2,
            output,
        )


if __name__ == "__main__":
    unittest.main()
