"""FS-UAE Launcher finds its base directory and the folders in it.

Runs FS-UAE Launcher's list-dirs tool (no GUI) in an isolated per-user
environment (HOME, XDG_CONFIG_HOME, XDG_DATA_HOME in a temporary
directory) and checks the directories it uses and what it creates. Linux
and macOS only, where the environment isolates the per-user locations. Run
from the repository's root with:

  python3 -m unittest discover -s tests/directories -v
"""

import ast
import json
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

    def list_dirs(self, *args: str, launcher: Path = LAUNCHER) -> dict[str, str]:
        """The directories list-dirs prints, by name."""
        process = subprocess.run(
            [sys.executable, str(launcher), "list-dirs", *args],
            cwd=self.root,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        dirs = {}
        for line in process.stdout.splitlines():
            name, _, value = line.partition(" ")
            if name.endswith(("_dir", "_dirs", "_file")):
                dirs[name] = value
        return dirs

    def assert_folders(self, dirs: dict[str, str], base: Path) -> None:
        """The folders of FS-UAE Launcher's base directory base."""
        self.assertEqual(dirs["base_dir"], str(base))
        expected = {
            "kickstarts_dir": "Kickstarts",
            "configurations_dir": "Configurations",
            "floppies_dir": "Floppies",
            "hard_drives_dir": "Hard Drives",
            "cdroms_dir": "CD-ROMs",
            "save_states_dir": "Save States",
            "controllers_dir": "Controllers",
            "themes_dir": "Themes",
            "cache_dir": "Cache",
            "logs_dir": "Cache/Logs",
            "data_dir": "Data",
            "plugins_dir": "System",
            "settings_file": "Settings.ini",
        }
        self.assertEqual(
            {key: dirs[key] for key in expected},
            {key: str(base / name) for key, name in expected.items()},
        )

    def test_home_fs_uae(self) -> None:
        base = self.home / "FS-UAE"
        base.mkdir()

        dirs = self.list_dirs()

        self.assert_folders(dirs, base)
        self.assertEqual(
            ast.literal_eval(dirs["kickstarts_dirs"]),
            [str(base / "Kickstarts")],
        )
        self.assertFalse((base / "ROMs").exists())
        self.assertFalse((base / "Logs").exists())
        self.assertFalse((base / "Paths.ini").exists())
        self.assertFalse((self.home / ".local").exists())

    @unittest.skipIf(shutil.which("xdg-user-dir") is None, "no xdg-user-dir")
    @unittest.skipUnless(sys.platform == "linux", "xdg-user-dir is for Linux")
    def test_documents_fs_uae_on_a_new_system(self) -> None:
        self.config_home.mkdir()
        (self.config_home / "user-dirs.dirs").write_text(
            'XDG_DOCUMENTS_DIR="$HOME/Dokumenter"\n', "UTF-8"
        )

        dirs = self.list_dirs()

        base = self.home / "Dokumenter/FS-UAE"
        self.assert_folders(dirs, base)
        self.assertTrue((base / "Kickstarts").is_dir())
        self.assertFalse((self.home / "FS-UAE").exists())

    def test_settings_ini_in_data_still(self) -> None:
        base = self.home / "FS-UAE"
        (base / "Data").mkdir(parents=True)
        (base / "Data/Settings.ini").write_text("[settings]\n", "UTF-8")

        dirs = self.list_dirs()

        self.assertEqual(dirs["settings_file"], str(base / "Data/Settings.ini"))

    def test_settings_ini_at_the_top_before_data(self) -> None:
        base = self.home / "FS-UAE"
        (base / "Data").mkdir(parents=True)
        (base / "Data/Settings.ini").write_text("[settings]\n", "UTF-8")
        (base / "Settings.ini").write_text("[settings]\n", "UTF-8")

        dirs = self.list_dirs()

        self.assertEqual(dirs["settings_file"], str(base / "Settings.ini"))

    def test_home_fs_uae_before_documents(self) -> None:
        base = self.home / "FS-UAE"
        base.mkdir()
        (self.home / "Documents/FS-UAE").mkdir(parents=True)

        self.assert_folders(self.list_dirs(), base)

    def test_paths_ini_is_not_read(self) -> None:
        base = self.home / "FS-UAE"
        base.mkdir()
        self.data_dir.mkdir(parents=True)
        text = "[paths]\nbase_dir = .\nroms_dir = ROMs\n"
        (self.data_dir / "Paths.ini").write_text(text, "UTF-8")
        (base / "Paths.ini").write_text("[paths]\nbase_dir = ..\n", "UTF-8")

        dirs = self.list_dirs()

        self.assert_folders(dirs, base)
        self.assertEqual(os.listdir(self.data_dir), ["Paths.ini"])
        self.assertEqual((self.data_dir / "Paths.ini").read_text(), text)

    def test_environment_variable(self) -> None:
        chosen = self.root / "Environment"
        self.env["FS_UAE_BASE_DIR"] = str(chosen)

        self.assert_folders(self.list_dirs(), chosen)
        self.assertFalse((self.home / "FS-UAE").exists())

    def test_base_dir_option_before_environment(self) -> None:
        option = self.root / "Option"
        self.env["FS_UAE_BASE_DIR"] = str(self.root / "Environment")

        self.assert_folders(self.list_dirs("--base-dir=Option"), option)
        self.assertFalse((self.root / "Environment").exists())

    def test_base_dir_files(self) -> None:
        (self.home / "FS-UAE").mkdir()
        # fs-uae-launcher's is read before fs-uae's.
        for app_name in ("fs-uae", "fs-uae-launcher"):
            with self.subTest(app_name=app_name):
                folder = self.config_home / app_name
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "base-dir").write_text(f"~/From {app_name}\n", "UTF-8")

                self.assert_folders(self.list_dirs(), self.home / f"From {app_name}")

    def make_portable(self) -> tuple[Path, Path]:
        """A portable folder, and FS-UAE Launcher in a folder below it."""
        portable = self.root / "Portable"
        portable.mkdir()
        (portable / "Portable.ini").write_bytes(b"")
        program_dir = portable / "Programs/Launcher"
        program_dir.mkdir(parents=True)
        launcher = program_dir / "fs-uae-launcher"
        launcher.symlink_to(LAUNCHER)
        return portable, launcher

    def test_portable_before_environment(self) -> None:
        portable, launcher = self.make_portable()
        self.env["FS_UAE_BASE_DIR"] = str(self.root / "Environment")

        dirs = self.list_dirs(launcher=launcher)

        self.assert_folders(dirs, portable)
        self.assertFalse((self.root / "Environment").exists())
        self.assertFalse((self.home / "FS-UAE").exists())

    def test_portable_ini_moves_folders(self) -> None:
        portable, launcher = self.make_portable()
        (portable / "Portable.ini").write_text(
            "[directories]\nkickstarts_dir = Amiga/Kickstarts\n", "UTF-8"
        )

        dirs = self.list_dirs(launcher=launcher)

        self.assertEqual(dirs["kickstarts_dir"], str(portable / "Amiga/Kickstarts"))
        self.assertEqual(dirs["floppies_dir"], str(portable / "Floppies"))

    def test_openretro_mode(self) -> None:
        openretro = self.home / "OpenRetro"
        (openretro / "ROMs").mkdir(parents=True)

        dirs = self.list_dirs("--openretro")

        self.assertEqual(dirs["base_dir"], str(openretro))
        self.assertEqual(dirs["kickstarts_dir"], str(openretro / "Media/ROMs"))
        self.assertEqual(dirs["configurations_dir"], str(openretro / "Data/Configs"))
        self.assertEqual(
            ast.literal_eval(dirs["kickstarts_dirs"]),
            [str(openretro / "Media/ROMs")],
        )
        self.assertFalse((self.home / "FS-UAE").exists())

    def test_openretro_base_dir_variable(self) -> None:
        self.env["OPENRETRO_BASE_DIR"] = str(self.root / "Retro")
        self.env["FS_UAE_BASE_DIR"] = str(self.root / "Environment")

        dirs = self.list_dirs("--openretro")

        self.assertEqual(dirs["base_dir"], str(self.root / "Retro"))
        self.assertFalse((self.root / "Environment").exists())

    def test_roms_searched_after_kickstarts(self) -> None:
        base = self.home / "FS-UAE"
        for name in ("ROMs", "roms"):
            with self.subTest(name=name):
                shutil.rmtree(base, ignore_errors=True)
                (base / name).mkdir(parents=True)

                dirs = self.list_dirs()

                self.assertEqual(
                    ast.literal_eval(dirs["kickstarts_dirs"]),
                    [str(base / "Kickstarts"), str(base / name)],
                )

    def run_python(self, code: str) -> list[str]:
        """Runs code with FS-UAE Launcher's modules, from the test's root
        (not in development mode, so side by side is the root). Returns
        what code prints with print_result()."""
        code = "def print_result(value):\n    print('result', value)\n" + code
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
        return [line[7:] for line in process.stdout.splitlines() if line.startswith("result ")]

    def test_looking_for_base_dir_files_creates_no_folders(self) -> None:
        (self.home / "FS-UAE").mkdir()

        self.list_dirs()

        self.assertFalse((self.config_home / "fs-uae").exists())
        self.assertFalse((self.config_home / "fs-uae-launcher").exists())

    def test_base_dir_source(self) -> None:
        (self.home / "FS-UAE").mkdir()
        code = "import fsboot\nprint_result(fsboot.base_dir_source())\n"
        self.assertEqual(self.run_python(code), ["default"])
        self.assertEqual(
            self.run_python("import sys\nsys.argv.append('--base-dir=Option')\n" + code),
            ["option"],
        )
        self.env["FS_UAE_BASE_DIR"] = str(self.root / "Environment")
        self.assertEqual(self.run_python(code), ["environment"])
        del self.env["FS_UAE_BASE_DIR"]
        (self.config_home / "fs-uae").mkdir(parents=True)
        (self.config_home / "fs-uae/base-dir").write_text("~/Chosen\n", "UTF-8")
        self.assertEqual(self.run_python(code), ["file"])

    def test_save_base_dir(self) -> None:
        (self.home / "FS-UAE").mkdir()
        chosen = self.home / "Chosen"
        # The launcher's own base-dir file would hide FS-UAE 3's: removed.
        launcher_file = self.config_home / "fs-uae-launcher/base-dir"
        launcher_file.parent.mkdir(parents=True)
        launcher_file.write_text("~/Old\n", "UTF-8")

        results = self.run_python(
            "import fsboot\n"
            "print_result(fsboot.base_dir())\n"
            f"fsboot.save_base_dir({str(chosen)!r})\n"
            "print_result(fsboot.next_base_dir())\n"
        )

        self.assertEqual(results, [str(self.home / "Old"), str(chosen)])
        self.assertEqual((self.config_home / "fs-uae/base-dir").read_text("UTF-8"), f"{chosen}\n")
        self.assertFalse(launcher_file.exists())
        self.assertEqual(self.list_dirs()["base_dir"], str(chosen))

    def test_save_base_dir_none_goes_back_to_the_default(self) -> None:
        base = self.home / "FS-UAE"
        base.mkdir()
        file = self.config_home / "fs-uae/base-dir"
        file.parent.mkdir(parents=True)
        file.write_text("~/Chosen\n", "UTF-8")

        results = self.run_python(
            "import fsboot\n"
            "print_result(fsboot.next_base_dir())\n"
            "fsboot.save_base_dir(None)\n"
            "print_result(fsboot.next_base_dir())\n"
        )

        self.assertEqual(results, [str(self.home / "Chosen"), str(base)])
        self.assertFalse(file.exists())
        self.assertEqual(self.list_dirs()["base_dir"], str(base))

    def test_kickstarts_found_in_kickstarts_and_roms(self) -> None:
        base = self.root / "Base"
        self.env["FS_UAE_BASE_DIR"] = str(base)
        (base / "Kickstarts").mkdir(parents=True)
        (base / "ROMs").mkdir()
        in_kickstarts = base / "Kickstarts/first.rom"
        in_kickstarts.write_bytes(b"\x11" * 1024)
        in_roms = base / "ROMs/second.rom"
        in_roms.write_bytes(b"\x22" * 1024)

        (scanned, looked_up) = self.run_python(
            "import json\n"
            "from fsgs.FSGSDirectories import FSGSDirectories\n"
            "from fsgs.amiga.launchhandler import LaunchHandler\n"
            "from fsgs.filedatabase import FileDatabase\n"
            "from launcher.startup_scan import StartupScan\n"
            "StartupScan.kickstart_startup_scan()\n"
            "database = FileDatabase.get_instance()\n"
            "print_result(json.dumps(sorted(\n"
            "    path\n"
            "    for folder in FSGSDirectories.get_kickstarts_dirs()\n"
            "    for path in database.find_local_roms(folder)\n"
            ")))\n"
            "print_result(json.dumps([\n"
            "    LaunchHandler.lookup_rom_from_src(name)\n"
            "    for name in ('first.rom', 'second.rom', 'third.rom')\n"
            "]))\n"
        )

        self.assertEqual(json.loads(scanned), [str(in_kickstarts), str(in_roms)])
        self.assertEqual(json.loads(looked_up), [str(in_kickstarts), str(in_roms), None])

    def find_executable(self, name: str = "fs-uae") -> str:
        """The executable FS-UAE Launcher finds for name, or "None"."""
        (found,) = self.run_python(
            "from fsgs.plugins.pluginexecutablefinder import find_executable\n"
            f"print_result(find_executable({name!r}))\n"
        )
        return found

    def add_plugin(self, plugins_dir: Path, plugin: str = "Hatari", name: str = "hatari") -> str:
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

    def test_plugin_found_in_plugin_dirs_in_order(self) -> None:
        base = self.home / "FS-UAE"
        cases = [
            (["System", "Plugins", "Data/Plugins"], "System"),
            (["Plugins", "Data/Plugins"], "Plugins"),
            (["Data/Plugins"], "Data/Plugins"),
        ]
        for dirs, expected_dir in cases:
            with self.subTest(dirs=dirs):
                shutil.rmtree(base, ignore_errors=True)
                base.mkdir(parents=True)
                found = {name: self.add_plugin(base / name) for name in dirs}

                self.assertEqual(self.find_executable("hatari"), found[expected_dir])

    def test_fs_uae_is_not_a_plugin(self) -> None:
        base = self.home / "FS-UAE"
        for plugins_dir in ["System", "Plugins", "Data/Plugins"]:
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
