"""The shared test cases of the data directory, Paths.ini and directory
detection, run against the Python implementation (fsboot/directories.py).

For each case in cases/ (the format is in FS-UAE 5's
od-fs/Docs/Development/Data directory and Paths.ini.md, "The shared test
cases"): builds the case's tree in a temporary directory, resolves with the
case's inputs, and compares the result, the Paths.ini it leaves and the tree
with the case's expectations. Also checks the per-user locations of the
platform it runs on, from a made-up environment.

The cases are copies (see test_copied_files.py); this runner is not. Run
from the repository's root with:

  python3 -m unittest discover -s tests/directories -v
"""

import errno
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from fsboot import directories

TEST_DIR = Path(__file__).resolve().parent
CASES_DIR = TEST_DIR / "cases"
ROOT_PATH = re.compile(r"\{root\}([^\n]*)")


def with_root(text: str, root: Path) -> str:
    """{root} replaced by the root, and the path after it (to the end of
    the line, with /) put in the platform's form."""
    return ROOT_PATH.sub(
        lambda match: str(root) + match[1].replace("/", os.sep), text
    )


def build_tree(root: Path, tree: dict[str, Any]) -> None:
    """Folders end with / (and have null); files have their text, or
    {"hex": ...} for bytes."""
    for name, content in tree.items():
        path = root / name
        if name.endswith("/"):
            path.mkdir(parents=True, exist_ok=True)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, dict):
            path.write_bytes(bytes.fromhex(content["hex"]))
        else:
            text = with_root(content, root)
            path.write_bytes(text.encode("UTF-8"))


def list_tree(root: Path) -> set[str]:
    """Every folder (with a trailing /) and file under root, relative,
    with /."""
    paths = set()
    for dir_path, dir_names, file_names in os.walk(root):
        relative = Path(dir_path).relative_to(root)
        for name in dir_names:
            paths.add((relative / name).as_posix() + "/")
        for name in file_names:
            paths.add((relative / name).as_posix())
    return paths


def with_parents(path: str) -> set[str]:
    """A path in the tree and its parent folders, as list_tree() gives
    them."""
    parts = path.rstrip("/").split("/")
    result = {"/".join(parts[:i]) + "/" for i in range(1, len(parts))}
    result.add(path)
    return result


def parse_paths_ini(data: bytes) -> tuple[bool, dict[str, str]]:
    """Whether the file starts with a comment header, and its [paths]
    section's keys and values.

    Deliberately simple: the expected files are the ones detection writes,
    which are valid."""
    lines = data.decode("UTF-8").splitlines()
    has_header = bool(lines) and lines[0].startswith("#")
    values = {}
    section = None
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        key, _, value = line.partition("=")
        if section == "paths":
            values[key.strip()] = value.strip()
    return has_header, values


class Case:
    def __init__(self, path: Path) -> None:
        self.name = path.stem
        data = json.loads(path.read_text(encoding="UTF-8"))
        self.description: str = data["description"]
        self.tree: dict[str, Any] = data.get("tree", {})
        self.inputs: dict[str, Any] = data["inputs"]
        self.expected: dict[str, Any] = data["expected"]
        self.requires: list[str] = data.get("requires", [])


class Callbacks:
    """The case's home directory and per-user locations, recording whether
    they were asked for, and its test hook."""

    def __init__(self, root: Path, inputs: dict[str, Any]) -> None:
        self.root = root
        self.inputs = inputs
        self.home_dir_called = False
        self.user_locations_called = False

    def path(self, value: str) -> str:
        return str(self.root / value)

    def get_home_dir(self) -> str | None:
        self.home_dir_called = True
        home_dir = self.inputs["home_dir"]
        return None if home_dir is None else self.path(home_dir)

    def get_user_locations(self) -> directories.UserLocations | None:
        self.user_locations_called = True
        locations = self.inputs["user_locations"]
        if locations is None:
            return None
        documents_dir = locations["documents_dir"]
        return directories.UserLocations(
            data_dir=self.path(locations["data_dir"]),
            documents_dir=(
                None if documents_dir is None else self.path(documents_dir)
            ),
            base_dir_files=[self.path(p) for p in locations["base_dir_files"]],
        )

    def before_publish(self, paths_ini: str) -> None:
        text = self.inputs["test_hook"]["paths_ini_before_publish"]
        Path(paths_ini).write_bytes(text.encode("UTF-8"))

    def make_input(self) -> directories.Input:
        inputs = self.inputs

        def optional_path(key: str) -> str | None:
            value = inputs.get(key)
            return None if value is None else self.path(value)

        hook = inputs.get("test_hook", {})
        return directories.Input(
            exe_dir=optional_path("exe_dir"),
            env_base_dir=optional_path("fs_uae_base_dir"),
            base_dir_option=optional_path("base_dir_option"),
            allow_write=inputs["allow_write"],
            timestamp=inputs["timestamp"],
            get_home_dir=self.get_home_dir,
            get_user_locations=self.get_user_locations,
            test_before_publish=(
                self.before_publish
                if hook.get("paths_ini_before_publish") is not None
                else None
            ),
            test_no_replace_rename_unsupported=bool(
                hook.get("no_replace_rename_unsupported")
            ),
        )


class DirectoriesTestCase(unittest.TestCase):
    maxDiff = None

    def run_case(self, case: Case) -> None:
        with tempfile.TemporaryDirectory(prefix="directories-case-") as temp:
            root = Path(temp) / "root"
            root.mkdir()
            for requirement in case.requires:
                self.check_requirement(requirement, root)
            build_tree(root, case.tree)
            files_before = self.read_files(root)
            tree_before = list_tree(root)
            callbacks = Callbacks(root, case.inputs)
            result = directories.resolve(callbacks.make_input())
            create_error = self.create_dirs(case, result)
            self.check_result(case, root, callbacks, result, create_error)
            self.check_paths_ini(case, root, files_before)
            self.check_hook_paths_ini(case, root)
            self.check_tree(case, root, tree_before)

    def check_requirement(self, requirement: str, root: Path) -> None:
        if requirement == "case_sensitive_file_system":
            (root / "probe").mkdir()
            sensitive = not (root / "PROBE").exists()
            (root / "probe").rmdir()
            if not sensitive:
                self.skipTest("needs a case-sensitive file system")
        elif requirement == "windows":
            if sys.platform != "win32":
                self.skipTest("needs Windows")
        else:
            self.fail(f"unknown requirement: {requirement}")

    def create_dirs(
        self, case: Case, result: directories.Result
    ) -> directories.Error | None:
        if result.error is not None:
            return None
        if case.inputs.get("create_startup_dirs"):
            error = directories.create_startup_dirs(result)
            if error is not None:
                return error
        for key in case.inputs.get("create_dirs", []):
            error = directories.create_dir(result, key)
            if error is not None:
                return error
        return None

    def read_files(self, root: Path) -> dict[str, bytes]:
        return {
            path: (root / path).read_bytes()
            for path in list_tree(root)
            if not path.endswith("/")
        }

    def relative(self, root: Path, value: str) -> str:
        """A result path relative to the root, with /, or the path itself
        when outside it."""
        path = Path(value)
        self.assertTrue(path.is_absolute(), f"not absolute: {value}")
        try:
            return path.relative_to(root).as_posix()
        except ValueError:
            return value

    def check_result(
        self,
        case: Case,
        root: Path,
        callbacks: Callbacks,
        result: directories.Result,
        create_error: directories.Error | None,
    ) -> None:
        expected = case.expected
        error = expected.get("error")
        if error is None:
            self.assertIsNone(result.error, result.error)
        else:
            self.assertIsNotNone(result.error, "resolving fails")
            assert result.error is not None
            actual_error: dict[str, Any] = {"code": result.error.code}
            if "path" in error:
                actual_error["path"] = self.relative(root, result.error.path)
            if "line" in error:
                actual_error["line"] = result.error.line
            self.assertEqual(actual_error, error, result.error.message)
            self.assertTrue(result.error.message, "an error has a message")

        if "lookup" in expected:
            self.assertEqual(result.lookup, expected["lookup"], "lookup")
        if "paths_ini_status" in expected:
            self.assertEqual(
                result.paths_ini_status,
                expected["paths_ini_status"],
                "paths_ini_status",
            )
        for key in ("paths_ini", "base_dir", "settings_file"):
            if key in expected:
                actual = self.relative(root, getattr(result, key))
                self.assertEqual(actual, expected[key], key)
        if "directories" in expected:
            actual_dirs = {
                key: self.relative(root, value)
                for key, value in result.directories.items()
            }
            self.assertEqual(actual_dirs, expected["directories"])
        called = expected.get("called", {})
        if "home_dir" in called:
            self.assertEqual(
                callbacks.home_dir_called, called["home_dir"], "home_dir"
            )
        if "user_locations" in called:
            self.assertEqual(
                callbacks.user_locations_called,
                called["user_locations"],
                "user_locations",
            )

        expected_create_error = expected.get("create_error")
        if expected_create_error is None:
            self.assertIsNone(create_error, create_error)
        else:
            self.assertIsNotNone(create_error, "creating fails")
            assert create_error is not None
            actual = {
                "code": create_error.code,
                "path": self.relative(root, create_error.path),
            }
            self.assertEqual(actual, expected_create_error)
            self.assertTrue(create_error.message, "an error has a message")

    def check_paths_ini(
        self, case: Case, root: Path, files_before: dict[str, bytes]
    ) -> None:
        expected = case.expected
        if expected.get("paths_ini_status") == "written":
            path = root / expected["paths_ini"]
            has_header, values = parse_paths_ini(path.read_bytes())
            self.assertTrue(
                has_header,
                "a written Paths.ini starts with its comment header",
            )
            expected_values = {
                key: with_root(value, root)
                for key, value in expected["paths_ini_values"].items()
            }
            self.assertEqual(values, expected_values)
        # Nothing else changes a file that was there.
        files_after = self.read_files(root)
        for name, data in files_before.items():
            self.assertEqual(files_after.get(name), data, f"{name} changed")

    def hook_paths_ini(self, case: Case) -> str | None:
        """Where the test hook creates Paths.ini, relative to the root, or
        None."""
        hook = case.inputs.get("test_hook", {})
        if hook.get("paths_ini_before_publish") is None:
            return None
        expected = case.expected
        if "error" in expected:
            path = expected["error"]["path"]
        else:
            path = expected["paths_ini"]
        assert isinstance(path, str)
        return path

    def check_hook_paths_ini(self, case: Case, root: Path) -> None:
        """A Paths.ini the test hook created (another product's) is left as
        it was written."""
        path = self.hook_paths_ini(case)
        if path is not None:
            text = case.inputs["test_hook"]["paths_ini_before_publish"]
            self.assertEqual(
                (root / path).read_bytes(),
                text.encode("UTF-8"),
                f"{path} changed",
            )

    def check_tree(
        self, case: Case, root: Path, tree_before: set[str]
    ) -> None:
        """Nothing appears in the tree but a written Paths.ini, one the test
        hook created and the created directories."""
        expected_tree = set(tree_before)
        if case.expected.get("paths_ini_status") == "written":
            expected_tree |= with_parents(case.expected["paths_ini"])
        hook_paths_ini = self.hook_paths_ini(case)
        if hook_paths_ini is not None:
            expected_tree |= with_parents(hook_paths_ini)
        for created in case.expected.get("created", []):
            expected_tree |= with_parents(created.rstrip("/") + "/")
        self.assertEqual(sorted(list_tree(root)), sorted(expected_tree))


def add_case_tests() -> None:
    for path in sorted(CASES_DIR.glob("*.json")):
        case = Case(path)

        def test(self: DirectoriesTestCase, case: Case = case) -> None:
            self.run_case(case)

        test.__doc__ = case.description
        setattr(DirectoriesTestCase, f"test_{case.name}", test)


add_case_tests()


@unittest.skipIf(
    sys.platform == "win32", "the made-up environment is for POSIX systems"
)
class UserLocationsTestCase(unittest.TestCase):
    """The per-user locations layer on the platform the test runs on, in a
    made-up environment."""

    def environ(self, home: Path, **extra: str) -> dict[str, str]:
        environ = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("XDG_")
        }
        environ["HOME"] = str(home)
        environ.update(extra)
        return environ

    def test_default_locations_create_nothing(self) -> None:
        with tempfile.TemporaryDirectory(prefix="directories-home-") as temp:
            home = Path(temp)
            environ = self.environ(home)
            self.assertEqual(directories.get_home_dir(environ), str(home))
            locations = directories.get_user_locations(environ)
            assert locations is not None
            if sys.platform == "darwin":
                self.assertEqual(
                    locations.data_dir,
                    str(home / "Library/Application Support/FS-UAE"),
                )
                self.assertEqual(
                    locations.documents_dir, str(home / "Documents")
                )
                config = home / "Library/Preferences"
            else:
                self.assertEqual(
                    locations.data_dir, str(home / ".local/share/FS-UAE")
                )
                # Without user-dirs.dirs, Documents is the home directory,
                # as xdg-user-dir has it.
                self.assertEqual(locations.documents_dir, str(home))
                config = home / ".config"
            self.assertEqual(
                locations.base_dir_files,
                [
                    str(config / "fs-uae-launcher/base-dir"),
                    str(config / "fs-uae/base-dir"),
                ],
            )
            self.assertEqual(list_tree(home), set())

    def test_no_home_dir(self) -> None:
        environ = {
            key: value for key, value in os.environ.items() if key != "HOME"
        }
        self.assertIsNone(directories.get_home_dir(environ))
        self.assertIsNone(directories.get_user_locations(environ))

    @unittest.skipIf(sys.platform == "darwin", "XDG directories are Linux's")
    def test_xdg_locations(self) -> None:
        with tempfile.TemporaryDirectory(prefix="directories-home-") as temp:
            home = Path(temp)
            config = home / "config"
            config.mkdir()
            (config / "user-dirs.dirs").write_text(
                "# A comment\n"
                'XDG_DESKTOP_DIR="$HOME/Desktop"\n'
                'XDG_DOCUMENTS_DIR="$HOME/Docs"\n'
            )
            environ = self.environ(
                home,
                XDG_CONFIG_HOME=str(config),
                XDG_DATA_HOME=str(home / "data"),
            )
            locations = directories.get_user_locations(environ)
            assert locations is not None
            self.assertEqual(locations.data_dir, str(home / "data/FS-UAE"))
            if shutil.which("xdg-user-dir") is not None:
                self.assertEqual(locations.documents_dir, str(home / "Docs"))
            else:
                # As FS-UAE Launcher has always done without xdg-user-dir.
                self.assertEqual(locations.documents_dir, str(home))
            self.assertEqual(
                locations.base_dir_files,
                [
                    str(config / "fs-uae-launcher/base-dir"),
                    str(config / "fs-uae/base-dir"),
                ],
            )
            self.assertEqual(
                list_tree(home), {"config/", "config/user-dirs.dirs"}
            )

    @unittest.skipIf(sys.platform == "darwin", "XDG directories are Linux's")
    def test_xdg_relative_and_empty(self) -> None:
        """XDG_DATA_HOME as SDL_GetPrefPath() takes it: whenever it is set,
        also relative or empty (where SDL appends /FS-UAE to nothing).
        XDG_CONFIG_HOME as GLib and xdg-user-dir take it: whenever it is not
        empty, also relative."""
        with tempfile.TemporaryDirectory(prefix="directories-home-") as temp:
            home = Path(temp)
            environ = self.environ(
                home, XDG_CONFIG_HOME="config", XDG_DATA_HOME="data"
            )
            locations = directories.get_user_locations(environ)
            assert locations is not None
            self.assertEqual(locations.data_dir, "data/FS-UAE")
            self.assertEqual(
                locations.base_dir_files,
                [
                    "config/fs-uae-launcher/base-dir",
                    "config/fs-uae/base-dir",
                ],
            )
            environ = self.environ(home, XDG_CONFIG_HOME="", XDG_DATA_HOME="")
            locations = directories.get_user_locations(environ)
            assert locations is not None
            self.assertEqual(locations.data_dir, "/FS-UAE")
            config = home / ".config"
            self.assertEqual(
                locations.base_dir_files,
                [
                    str(config / "fs-uae-launcher/base-dir"),
                    str(config / "fs-uae/base-dir"),
                ],
            )
            self.assertEqual(list_tree(home), set())


@unittest.skipUnless(sys.platform == "win32", "Windows' known folders")
class WindowsUserLocationsTestCase(unittest.TestCase):
    """Windows' per-user locations come from the shell's known folders,
    which the usual environment variables name too."""

    def test_known_folders(self) -> None:
        roaming = os.environ["APPDATA"]
        local = os.environ["LOCALAPPDATA"]
        self.assertEqual(directories.get_home_dir(), os.environ["USERPROFILE"])
        locations = directories.get_user_locations()
        assert locations is not None
        self.assertEqual(locations.data_dir, roaming + "\\FS-UAE")
        self.assertEqual(
            locations.base_dir_files,
            [
                roaming + "\\fs-uae-launcher\\base-dir",
                roaming + "\\fs-uae\\base-dir",
                local + "\\fs-uae\\base-dir",
            ],
        )
        assert locations.documents_dir is not None
        self.assertTrue(os.path.isabs(locations.documents_dir))


@unittest.skipIf(sys.platform == "win32", "Windows publishes with os.rename")
class NoHardLinksTestCase(unittest.TestCase):
    """On a file system that refuses hard links (FAT and exFAT), the first
    run still writes Paths.ini."""

    def test_paths_ini_written_without_hard_links(self) -> None:
        def refuse_link(source: str, destination: str) -> None:
            raise PermissionError(errno.EPERM, "Operation not permitted")

        with tempfile.TemporaryDirectory(prefix="directories-case-") as temp:
            root = Path(temp)
            input = directories.Input(
                get_home_dir=lambda: str(root / "home"),
                get_user_locations=lambda: directories.UserLocations(
                    data_dir=str(root / "data"),
                    documents_dir=None,
                    base_dir_files=[],
                ),
            )
            with mock.patch("os.link", refuse_link):
                result = directories.resolve(input)
            self.assertIsNone(result.error, result.error)
            self.assertEqual(result.paths_ini_status, "written")
            self.assertEqual(list_tree(root), {"data/", "data/Paths.ini"})
