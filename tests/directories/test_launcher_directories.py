"""FS-UAE Launcher finds its directories through Paths.ini.

Runs FS-UAE Launcher's list-dirs tool (no GUI) in an isolated per-user
environment (HOME, XDG_CONFIG_HOME, XDG_DATA_HOME in a temporary
directory) and checks the directories it uses, what it writes and what it
creates. Linux and macOS only, where the environment isolates the per-user
locations. Run from the repository's root with:

  python3 -m unittest discover -s tests/directories -v
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT_DIR / "fs-uae-launcher"


@unittest.skipIf(sys.platform == "win32", "needs a per-user environment")
class LauncherDirectoriesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.config_home = self.home / ".config"
        self.data_dir = self.home / ".local/share/FS-UAE"
        self.env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("FS_UAE_BASE_DIR", "OPENRETRO_BASE_DIR")
        }
        self.env.update(
            HOME=str(self.home),
            XDG_CONFIG_HOME=str(self.config_home),
            XDG_DATA_HOME=str(self.home / ".local/share"),
            PYTHONDONTWRITEBYTECODE="1",
            QT_QPA_PLATFORM="offscreen",
        )

    def run_launcher(
        self, *args: str, launcher: Path = LAUNCHER
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(launcher), *args],
            cwd=self.root,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )

    def list_dirs(
        self, *args: str, launcher: Path = LAUNCHER
    ) -> dict[str, str]:
        """The directories list-dirs prints, by name."""
        process = self.run_launcher("list-dirs", *args, launcher=launcher)
        self.assertEqual(process.returncode, 0, process.stderr)
        dirs = {}
        for line in process.stdout.splitlines():
            name, _, value = line.partition(" ")
            if name.endswith(("_dir", "_file", "_ini", "lookup")):
                dirs[name] = value
        return dirs

    def test_new_system_uses_the_data_directory(self) -> None:
        dirs = self.list_dirs()

        self.assertEqual(dirs["lookup"], "data_dir")
        self.assertEqual(dirs["base_dir"], str(self.data_dir))
        self.assertEqual(dirs["paths_ini"], str(self.data_dir / "Paths.ini"))
        self.assertEqual(dirs["kickstarts_dir"], str(self.data_dir / "ROMs"))
        self.assertEqual(
            dirs["hard_drives_dir"], str(self.data_dir / "Hard drives")
        )
        self.assertEqual(
            dirs["save_states_dir"], str(self.data_dir / "Save states")
        )
        self.assertEqual(
            dirs["settings_file"], str(self.data_dir / "Settings.ini")
        )
        paths_ini = (self.data_dir / "Paths.ini").read_text("UTF-8")
        self.assertIn("\nbase_dir = .\n", paths_ini)
        self.assertFalse((self.home / "FS-UAE").exists())
        self.assertFalse((self.config_home / "fs-uae").exists())
        self.assertFalse((self.config_home / "fs-uae-launcher").exists())

    def make_legacy_base_dir(self, base: Path) -> None:
        for name in (
            "Kickstarts",
            "Hard Drives",
            "Save States",
            "Data/Devs/Keyboards",
            "Data/Databases",
            "System",
        ):
            (base / name).mkdir(parents=True)
        (base / "WHDLoad.key").write_bytes(b"")
        (base / "Data/Settings.ini").write_text(
            "[settings]\nfullscreen = 1\n", "UTF-8"
        )

    def test_legacy_base_dir_keeps_its_folders(self) -> None:
        legacy = self.home / "FS-UAE"
        self.make_legacy_base_dir(legacy)

        dirs = self.list_dirs()

        self.assertEqual(dirs["lookup"], "data_dir")
        self.assertEqual(dirs["paths_ini"], str(self.data_dir / "Paths.ini"))
        self.assertEqual(dirs["base_dir"], str(legacy))
        self.assertEqual(dirs["kickstarts_dir"], str(legacy / "Kickstarts"))
        self.assertEqual(dirs["hard_drives_dir"], str(legacy / "Hard Drives"))
        self.assertEqual(dirs["save_states_dir"], str(legacy / "Save States"))
        self.assertEqual(
            dirs["keyboards_dir"], str(legacy / "Data/Devs/Keyboards")
        )
        self.assertEqual(dirs["databases_dir"], str(legacy / "Data/Databases"))
        self.assertEqual(dirs["plugins_dir"], str(legacy / "System"))
        self.assertEqual(dirs["whdload_dir"], str(legacy))
        self.assertEqual(
            dirs["settings_file"], str(legacy / "Data/Settings.ini")
        )
        self.assertEqual(dirs["covers_dir"], str(legacy / "Covers"))
        self.assertEqual(dirs["downloads_dir"], str(legacy / "Downloads"))
        paths_ini = (self.data_dir / "Paths.ini").read_text("UTF-8")
        self.assertIn(f"\nbase_dir = {legacy}\n", paths_ini)
        self.assertIn("\nroms_dir = Kickstarts\n", paths_ini)
        # The startup directories missing in it get their new names there.
        self.assertTrue((legacy / "Floppies").is_dir())
        self.assertFalse((legacy / "ROMs").exists())

    def test_existing_paths_ini_is_read(self) -> None:
        self.data_dir.mkdir(parents=True)
        (self.data_dir / "Paths.ini").write_text(
            "[paths]\nbase_dir = ../Amiga\nroms_dir = ~/ROMs\n"
            "settings_file = Prefs/Launcher.ini\n",
            "UTF-8",
        )
        base = self.data_dir / "../Amiga"

        dirs = self.list_dirs()

        self.assertEqual(dirs["kickstarts_dir"], str(self.home / "ROMs"))
        self.assertTrue((self.home / "ROMs").is_dir())
        self.assertTrue(
            os.path.samefile(dirs["floppies_dir"], base / "Floppies")
        )
        self.assertTrue(
            dirs["settings_file"].endswith("/Amiga/Prefs/Launcher.ini")
        )

    def test_portable_directory(self) -> None:
        portable = self.root / "Portable"
        legacy_dir = portable / "Kickstarts"
        legacy_dir.mkdir(parents=True)
        (portable / "Portable.ini").write_bytes(b"")
        program_dir = portable / "Programs/Launcher"
        program_dir.mkdir(parents=True)
        launcher = program_dir / "fs-uae-launcher"
        launcher.symlink_to(LAUNCHER)

        dirs = self.list_dirs(launcher=launcher)

        self.assertEqual(dirs["lookup"], "portable")
        self.assertEqual(dirs["base_dir"], str(portable))
        self.assertEqual(dirs["paths_ini"], str(portable / "Paths.ini"))
        self.assertEqual(dirs["kickstarts_dir"], str(legacy_dir))
        paths_ini = (portable / "Paths.ini").read_text("UTF-8")
        self.assertIn("\nbase_dir = .\n", paths_ini)
        self.assertIn("\nroms_dir = Kickstarts\n", paths_ini)
        self.assertFalse((self.home / ".local").exists())

    def test_base_dir_option_detects_in_memory(self) -> None:
        chosen = self.root / "Chosen"
        self.make_legacy_base_dir(chosen)
        self.data_dir.mkdir(parents=True)
        (self.data_dir / "Paths.ini").write_text(
            "[paths]\nbase_dir = .\nroms_dir = /nowhere/ROMs\n", "UTF-8"
        )

        dirs = self.list_dirs(f"--base-dir={chosen}")

        self.assertEqual(dirs["lookup"], "chosen")
        self.assertEqual(dirs["base_dir"], str(chosen))
        self.assertEqual(dirs["kickstarts_dir"], str(chosen / "Kickstarts"))
        self.assertEqual(
            dirs["settings_file"], str(chosen / "Data/Settings.ini")
        )
        self.assertFalse((chosen / "Paths.ini").exists())

    def test_base_dir_option_before_environment(self) -> None:
        option = self.root / "Option"
        (option / "Kickstarts").mkdir(parents=True)
        self.env["FS_UAE_BASE_DIR"] = str(self.root / "Environment")

        dirs = self.list_dirs(f"--base-dir={option}")

        self.assertEqual(dirs["base_dir"], str(option))
        self.assertEqual(dirs["kickstarts_dir"], str(option / "Kickstarts"))
        self.assertFalse((self.root / "Environment").exists())

    def test_relative_chosen_base_dir_is_made_absolute(self) -> None:
        for args, env in [
            (["--base-dir=Option"], {}),
            ([], {"FS_UAE_BASE_DIR": "Environment"}),
        ]:
            with self.subTest(args=args, env=env):
                self.env.update(env)

                dirs = self.list_dirs(*args)

                name = "Option" if args else "Environment"
                self.assertEqual(dirs["base_dir"], str(self.root / name))
                self.assertEqual(
                    dirs["kickstarts_dir"], str(self.root / name / "ROMs")
                )

    def test_environment_chooses_the_base_dir(self) -> None:
        chosen = self.root / "Environment"
        self.env["FS_UAE_BASE_DIR"] = str(chosen)

        dirs = self.list_dirs()

        self.assertEqual(dirs["lookup"], "chosen")
        self.assertEqual(dirs["base_dir"], str(chosen))
        self.assertEqual(dirs["kickstarts_dir"], str(chosen / "ROMs"))
        self.assertFalse((self.home / ".local").exists())

    def test_openretro_mode_keeps_its_own_lookup(self) -> None:
        self.data_dir.mkdir(parents=True)
        (self.data_dir / "Paths.ini").write_text(
            "[paths]\nbase_dir = .\n", "UTF-8"
        )
        openretro = self.home / "OpenRetro"

        dirs = self.list_dirs("--openretro")

        self.assertEqual(dirs["base_dir"], str(openretro))
        self.assertEqual(dirs["kickstarts_dir"], str(openretro / "Media/ROMs"))
        self.assertEqual(
            dirs["settings_file"], str(openretro / "Data/Settings.ini")
        )
        self.assertFalse((openretro / "Paths.ini").exists())

    def test_invalid_paths_ini_is_an_error(self) -> None:
        self.data_dir.mkdir(parents=True)
        paths_ini = self.data_dir / "Paths.ini"
        text = "[paths]\nbase_dir = .\nroms_dir\n"
        paths_ini.write_text(text, "UTF-8")

        process = self.run_launcher("list-dirs")

        self.assertNotEqual(process.returncode, 0)
        self.assertIn(f"{paths_ini}, line 3: ", process.stderr)
        self.assertEqual(paths_ini.read_text("UTF-8"), text)
        self.assertNotIn("Traceback", process.stderr)
        self.assertEqual(os.listdir(self.data_dir), ["Paths.ini"])

    def test_startup_creates_the_startup_directories(self) -> None:
        self.run_python("")

        self.assertEqual(
            sorted(os.listdir(self.data_dir)),
            [
                "CD-ROMs",
                "Configurations",
                "Floppies",
                "Hard drives",
                "Paths.ini",
                "Plugins",
                "ROMs",
            ],
        )

    def test_startup_directory_that_cannot_be_created(self) -> None:
        self.data_dir.mkdir(parents=True)
        paths_ini = self.data_dir / "Paths.ini"
        paths_ini.write_text(
            "[paths]\nbase_dir = .\nfloppies_dir = File/Floppies\n",
            "UTF-8",
        )
        (self.data_dir / "File").write_bytes(b"")

        process = self.run_launcher("list-dirs")

        self.assertNotEqual(process.returncode, 0)
        self.assertIn(str(self.data_dir / "File/Floppies"), process.stderr)
        self.assertIn(f"Its location is set in {paths_ini}", process.stderr)
        # It quits at startup.
        self.assertNotIn("Traceback", process.stderr)
        self.assertNotIn("\nlookup ", process.stdout)

    def run_python(self, code: str) -> list[str]:
        """Runs code after FS-UAE Launcher's startup, from the test's root
        (not in development mode, so side by side is the root). Returns
        what code prints with print_result()."""
        code = (
            "import fsboot\n"
            "assert fsboot.init_directories() is None\n"
            "def print_result(value):\n"
            "    print('result', value)\n" + code
        )
        env = dict(self.env, PYTHONPATH=str(ROOT_DIR))
        process = subprocess.run(
            [sys.executable, "-c", code],
            cwd=self.root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        return [
            line[7:]
            for line in process.stdout.splitlines()
            if line.startswith("result ")
        ]

    def find_executable(self, name: str = "fs-uae") -> str:
        """The executable FS-UAE Launcher finds for name, or "None"."""
        (found,) = self.run_python(
            "from fsgs.plugins.pluginexecutablefinder import find_executable\n"
            f"print_result(find_executable({name!r}))\n"
        )
        return found

    def add_plugin(
        self, plugins_dir: Path, plugin: str = "Hatari", name: str = "hatari"
    ) -> str:
        """The emulator name as the plugin plugin in plugins_dir."""
        from fsgs.plugins.pluginexecutablefinder import arch_name, os_name

        bin_dir = plugins_dir / plugin / os_name() / arch_name()
        if sys.platform == "darwin":
            exe = bin_dir / f"{plugin}.app/Contents/MacOS/{name}"
        else:
            exe = bin_dir / name
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(b"")
        return str(exe)

    def test_plugin_found_in_plugins_dir_first(self) -> None:
        base = self.data_dir
        base.mkdir(parents=True)
        (base / "Paths.ini").write_text(
            "[paths]\nbase_dir = .\nplugins_dir = My plugins\n", "UTF-8"
        )
        expected = self.add_plugin(base / "My plugins")
        self.add_plugin(base / "System")
        self.add_plugin(base / "Plugins")

        self.assertEqual(self.find_executable("hatari"), expected)

    def test_plugin_found_in_legacy_plugin_dirs_in_order(self) -> None:
        base = self.data_dir
        cases = [
            (["System", "Plugins", "Data/Plugins"], "System"),
            (["Plugins", "Data/Plugins"], "Plugins"),
            (["Data/Plugins"], "Data/Plugins"),
        ]
        for dirs, expected_dir in cases:
            with self.subTest(dirs=dirs):
                shutil.rmtree(base, ignore_errors=True)
                base.mkdir(parents=True)
                (base / "Paths.ini").write_text(
                    "[paths]\nbase_dir = .\nplugins_dir = New\n", "UTF-8"
                )
                found = {name: self.add_plugin(base / name) for name in dirs}

                self.assertEqual(
                    self.find_executable("hatari"), found[expected_dir]
                )

    def test_fs_uae_is_not_a_plugin(self) -> None:
        base = self.data_dir
        base.mkdir(parents=True)
        (base / "Paths.ini").write_text(
            "[paths]\nbase_dir = .\nplugins_dir = My plugins\n", "UTF-8"
        )
        for plugins_dir in ["My plugins", "System", "Plugins", "Data/Plugins"]:
            for name in ["fs-uae", "fs-uae-device-helper"]:
                self.add_plugin(base / plugins_dir, "FS-UAE", name)

        for name in ["fs-uae", "fs-uae-device-helper"]:
            with self.subTest(name=name):
                self.assertEqual(self.find_executable(name), "None")

    def test_fs_uae_found_in_own_installation(self) -> None:
        # The launcher's own folder: the test's root here, as for a system
        # install or the Linux download.
        exe = self.root / "fs-uae"
        exe.write_bytes(b"")

        self.assertEqual(self.find_executable(), str(exe))

    def test_fs_uae_3_found_before_fs_uae(self) -> None:
        for name in ["fs-uae", "fs-uae-device-helper"]:
            with self.subTest(name=name):
                (self.root / name).write_bytes(b"")
                exe = self.root / f"{name}-3"
                exe.write_bytes(b"")

                self.assertEqual(self.find_executable(name), str(exe))


if __name__ == "__main__":
    unittest.main()
