"""FS-UAE Launcher and the FS-UAE 3 it starts read the same Paths.ini.

Starts FS-UAE Launcher with a configuration file (it then starts FS-UAE 3
without showing its main window) in an isolated per-user environment (HOME
and the XDG directories in a temporary directory), and stops both as soon
as FS-UAE 3 has logged its directories. Each case has two Paths.ini files
naming different roms_dir values: the one both must read and one that they
must not. FS-UAE 3's log says which lookup step won and which Paths.ini it
read; the configuration FS-UAE Launcher wrote for it is checked separately,
since its kickstarts_dir and other *_dir keys override what FS-UAE 3 finds.

FS-UAE 3 is installed outside the tree FS-UAE Launcher runs from, in a
plugins_dir that every Paths.ini here names, so that in portable mode only
the base_dir FS-UAE Launcher passes can lead it to the portable directory.
Its fs-uae-device-helper, which FS-UAE Launcher runs to list the input
devices before the launch, is installed beside it: it takes no base_dir
option, so FS-UAE Launcher gives it the same lookup through
FS_UAE_BASE_DIR, and a chosen or portable run leaves the per-user data
directory alone (an invalid Paths.ini there must not stop the helper).

Linux only. Skipped without FS_UAE_3, the path to a built FS-UAE 3 that
finds its directories through Paths.ini. Run from the repository's root
with:

  FS_UAE_3=<build>/fs-uae python3 -m unittest \\
      tests.directories.test_cross_product -v
"""

import ast
import os
import platform
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
TIMEOUT = 60
# FS-UAE 3 logs this after its directories and the *_dir options are set.
LAST_LINE = "[PLUGINS] Initializing"
# FS-UAE Launcher's names for the plugin folders it looks in.
ARCH_NAMES = {
    "x86_64": "x86-64",
    "amd64": "x86-64",
    "aarch64": "ARM64",
    "arm64": "ARM64",
}
# The directories FS-UAE Launcher passes, by their folder names on a new
# system (floppies_dir is the launch's temporary folder).
DIR_NAMES = {
    "configurations_dir": "Configurations",
    "controllers_dir": "Controllers",
    "hard_drives_dir": "Hard drives",
    "cdroms_dir": "CD-ROMs",
    "save_states_dir": "Save states",
    "themes_dir": "Themes",
    "cache_dir": "Cache",
    "logs_dir": "Logs",
}


class Run:
    """What one launch left: FS-UAE Launcher's output, the configuration it
    wrote for FS-UAE 3, and FS-UAE 3's directories from its log."""

    def __init__(self, output: str, config: dict[str, str], log: str) -> None:
        self.output = output
        self.config = config
        self.log = log
        # "Directories: lookup <step>, Paths.ini <status>: <path>"
        self.lookup = ("", "", "")
        # "Directories: <key> = <value>" and "Directories: <name>: <value>"
        self.dirs: dict[str, str] = {}
        for line in log.splitlines():
            if not line.startswith("Directories: "):
                continue
            line = line[len("Directories: ") :]
            if line.startswith("lookup "):
                step, _, rest = line[len("lookup ") :].partition(
                    ", Paths.ini "
                )
                status, _, path = rest.partition(": ")
                self.lookup = (step, status, path)
            elif " = " in line:
                key, _, value = line.partition(" = ")
                self.dirs[key] = value
            else:
                name, _, value = line.partition(": ")
                self.dirs[name] = value


def written_config(output: str) -> dict[str, str]:
    """The configuration FS-UAE Launcher wrote for FS-UAE 3, read from the
    file it passed (empty before it started FS-UAE 3)."""
    lines = output.splitlines()
    if "FSUAE.start_with_config:" not in lines:
        return {}
    start = lines.index("FSUAE.start_with_config:")
    for line in lines[start:]:
        if line.startswith("FSUAE.start_with_args: "):
            args = ast.literal_eval(line[len("FSUAE.start_with_args: ") :])
            break
    else:
        return {}
    config = {}
    for line in Path(args[0]).read_text("UTF-8").splitlines()[1:]:
        key, _, value = line.partition(" = ")
        config[key] = value
    return config


def fs_uae_3_log(config: dict[str, str]) -> str:
    """FS-UAE 3's log, in the logs_dir passed to it ("" until it exists)."""
    if "logs_dir" not in config:
        return ""
    try:
        return Path(config["logs_dir"], "FS-UAE-3.log.txt").read_text(
            "UTF-8", "replace"
        )
    except FileNotFoundError:
        return ""


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux only")
class CrossProductTestCase(unittest.TestCase):
    fs_uae_3: Path
    arch: str

    @classmethod
    def setUpClass(cls) -> None:
        executable = os.environ.get("FS_UAE_3", "")
        if not executable or not Path(executable).is_file():
            raise unittest.SkipTest(
                "FS_UAE_3 is not the path to a built FS-UAE 3"
            )
        arch = ARCH_NAMES.get(platform.machine().lower())
        if arch is None:
            raise unittest.SkipTest(
                f"no plugin folder for {platform.machine()}"
            )
        cls.fs_uae_3 = Path(executable).resolve()
        cls.arch = arch

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="fs-uae-cross-product-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.data_dir = self.home / ".local/share/FS-UAE"
        self.plugins_dir = self.root / "Plugins"
        fs_uae_3 = self.plugins_dir / "FS-UAE/Linux" / self.arch / "fs-uae"
        fs_uae_3.parent.mkdir(parents=True)
        fs_uae_3.symlink_to(self.fs_uae_3)
        helper = self.fs_uae_3.parent / "fs-uae-device-helper"
        if not helper.is_file():
            self.skipTest(f"no fs-uae-device-helper next to {self.fs_uae_3}")
        (fs_uae_3.parent / helper.name).symlink_to(helper)
        (self.root / "tmp").mkdir()
        self.env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("FS_UAE_BASE_DIR", "OPENRETRO_BASE_DIR")
        }
        self.env.update(
            HOME=str(self.home),
            XDG_CONFIG_HOME=str(self.home / ".config"),
            XDG_DATA_HOME=str(self.home / ".local/share"),
            XDG_CACHE_HOME=str(self.home / ".cache"),
            TMPDIR=str(self.root / "tmp"),
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONUNBUFFERED="1",
            QT_QPA_PLATFORM="offscreen",
            SDL_AUDIODRIVER="dummy",
        )

    def install_launcher(self, prefix: Path) -> Path:
        """FS-UAE Launcher installed in <prefix>/bin, with its resources in
        <prefix>/share."""
        launcher = prefix / "bin/fs-uae-launcher"
        launcher.parent.mkdir(parents=True)
        launcher.symlink_to(ROOT_DIR / "fs-uae-launcher")
        share = prefix / "share/fs-uae-launcher"
        share.parent.mkdir(parents=True)
        share.symlink_to(ROOT_DIR / "share/fs-uae-launcher")
        return launcher

    def write_paths_ini(
        self, folder: Path, roms_dir: str, base_dir: str = "."
    ) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "Paths.ini"
        path.write_text(
            f"[paths]\nbase_dir = {base_dir}\nroms_dir = {roms_dir}\n"
            f"plugins_dir = {self.plugins_dir}\n",
            "UTF-8",
        )
        return path

    def launch(self, launcher: Path, *args: str) -> Run:
        """Starts FS-UAE Launcher with a configuration file and stops it
        and FS-UAE 3 when FS-UAE 3 has logged its directories, or when
        FS-UAE Launcher has exited."""
        config_file = self.root / "Test.fs-uae"
        # The log is then written as it goes, so it can be watched.
        config_file.write_text(
            "[fs-uae]\namiga_model = A500\nlog_flush = 1\n", "UTF-8"
        )
        output_file = self.root / "launcher.txt"
        with output_file.open("wb") as output:
            process = subprocess.Popen(
                [
                    sys.executable,
                    str(launcher),
                    # FS-UAE Launcher removes SDL_VIDEODRIVER from the
                    # environment it gives FS-UAE 3, then adds the
                    # settings whose keys are upper case.
                    "--settings:SDL_VIDEODRIVER=offscreen",
                    *args,
                    str(config_file),
                ],
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                cwd=self.root,
                env=self.env,
                start_new_session=True,
            )
        try:
            config: dict[str, str] = {}
            deadline = time.monotonic() + TIMEOUT
            while time.monotonic() < deadline:
                exited = process.poll() is not None
                if not config:
                    config = written_config(
                        output_file.read_text("UTF-8", "replace")
                    )
                if LAST_LINE in fs_uae_3_log(config) or exited:
                    break
                time.sleep(0.1)
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        text = output_file.read_text("UTF-8", "replace")
        config = written_config(text)
        log = fs_uae_3_log(config)
        run = Run(text, config, log)
        self.assertTrue(config, f"FS-UAE 3 was not started:\n{text[-3000:]}")
        self.assertIn(
            "settings_file",
            run.dirs,
            f"FS-UAE 3 logged no directories:\n{log[-3000:]}\n{text[-3000:]}",
        )
        return run

    def assert_device_helper_listed(self, run: Run) -> None:
        """The device helper listed the devices (and did not fail)."""
        self.assertIn("# End", run.output)
        self.assertNotIn("fs-uae-device-helper --list failed", run.output)

    def assert_config_dirs(
        self, config: dict[str, str], base: Path, roms_dir: Path
    ) -> None:
        """The directories FS-UAE Launcher passed: absolute, under base."""
        expected = {key: str(base / name) for key, name in DIR_NAMES.items()}
        expected["kickstarts_dir"] = str(roms_dir)
        expected["plugins_dir"] = str(self.plugins_dir)
        self.assertEqual({key: config.get(key) for key in expected}, expected)

    def test_data_directory(self) -> None:
        base = self.root / "Base"
        paths_ini = self.write_paths_ini(
            self.data_dir, "Data directory ROMs", base_dir=str(base)
        )
        # FS-UAE 3 reads this one if it is given the base directory.
        self.write_paths_ini(base, "Base directory ROMs")
        launcher = self.install_launcher(self.root / "usr")

        run = self.launch(launcher)

        self.assert_device_helper_listed(run)
        roms_dir = base / "Data directory ROMs"
        self.assertEqual(run.lookup, ("data_dir", "read", str(paths_ini)))
        self.assertEqual(run.dirs["roms_dir"], str(roms_dir))
        self.assertNotIn("base_dir", run.config)
        self.assert_config_dirs(run.config, base, roms_dir)

    def test_chosen_base_directory(self) -> None:
        chosen = self.root / "Chosen"
        paths_ini = self.write_paths_ini(chosen, "Chosen ROMs")
        # Not read by any of them: not even its error counts.
        self.data_dir.mkdir(parents=True)
        invalid = "[paths]\nbase_dir = .\nnot a key and a value\n"
        (self.data_dir / "Paths.ini").write_text(invalid, "UTF-8")
        launcher = self.install_launcher(self.root / "usr")

        run = self.launch(launcher, f"--base-dir={chosen}")

        self.assert_device_helper_listed(run)
        self.assertEqual(
            sorted(p.name for p in self.data_dir.iterdir()), ["Paths.ini"]
        )

        roms_dir = chosen / "Chosen ROMs"
        self.assertEqual(run.lookup, ("chosen", "read", str(paths_ini)))
        self.assertEqual(run.dirs["roms_dir"], str(roms_dir))
        self.assertEqual(run.config["base_dir"], str(chosen))
        self.assert_config_dirs(run.config, chosen, roms_dir)

    def test_portable_directory(self) -> None:
        portable = self.root / "Portable"
        portable.mkdir()
        (portable / "Portable.ini").write_bytes(b"")
        paths_ini = self.write_paths_ini(portable, "Portable ROMs")
        self.write_paths_ini(self.data_dir, "Data directory ROMs")
        launcher = self.install_launcher(portable)

        run = self.launch(launcher)

        self.assert_device_helper_listed(run)
        self.assertEqual(
            sorted(p.name for p in self.data_dir.iterdir()), ["Paths.ini"]
        )

        # FS-UAE 3, outside the portable directory, finds it only through
        # the base_dir passed, which makes it a chosen base directory.
        exe_dir = Path(run.dirs["executable's directory"])
        self.assertFalse(exe_dir.is_relative_to(portable), exe_dir)
        roms_dir = portable / "Portable ROMs"
        self.assertEqual(run.lookup, ("chosen", "read", str(paths_ini)))
        self.assertEqual(run.dirs["roms_dir"], str(roms_dir))
        self.assertEqual(run.config["base_dir"], str(portable))
        self.assert_config_dirs(run.config, portable, roms_dir)


if __name__ == "__main__":
    unittest.main()
