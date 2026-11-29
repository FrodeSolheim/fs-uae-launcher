"""The data directory, Paths.ini and directory detection.

Finds the data directory, reads Paths.ini or runs directory detection and
writes it, and resolves the known directories and the settings file, as
"Data directory and Paths.ini.md" in FS-UAE 5's od-fs/Docs/Development
specifies. The same as FS-UAE's and FS-UAE 3's C implementation
(fsuae-directories.c), and checked by the same shared test cases.

Standard library only, with no dependency on the rest of FS-UAE Launcher, so
that it can be shared. It logs nothing; errors are returned as values for the
product to show and log.

Two layers: the per-user locations (get_home_dir() and get_user_locations()),
read from the real environment, creating nothing; and resolve(), which takes
them as callbacks in its Input, so that tests and products can supply their
own.
"""

import errno
import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum

_WINDOWS = sys.platform == "win32"
_SEPARATOR = "\\" if _WINDOWS else "/"

# The known directories, in the specification's table order: the Paths.ini
# key, the folder name under the base directory, and where FS-UAE 3 and
# FS-UAE Launcher kept it in a legacy base directory, in the order they are
# looked for.
_KNOWN_DIR_INFOS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("roms_dir", "ROMs", ("Kickstarts",)),
    ("configurations_dir", "Configurations", ("Configurations",)),
    ("floppies_dir", "Floppies", ("Floppies",)),
    ("hard_drives_dir", "Hard drives", ("Hard Drives",)),
    ("cdroms_dir", "CD-ROMs", ("CD-ROMs",)),
    ("save_states_dir", "Save states", ("Save States",)),
    ("controllers_dir", "Controllers", ("Controllers",)),
    ("keyboards_dir", "Keyboards", ("Data/Devs/Keyboards",)),
    ("themes_dir", "Themes", ("Themes",)),
    ("shaders_dir", "Shaders", ("Data/Shaders",)),
    ("plugins_dir", "Plugins", ("Plugins", "System", "Data/Plugins")),
    ("floppy_sounds_dir", "Floppy sounds", ("Floppy Sounds",)),
    # Its legacy location is the base directory itself, when WHDLoad's files
    # are there.
    ("whdload_dir", "WHDLoad", ()),
    ("saves_dir", "Saves", ("Data/Saves",)),
    ("images_dir", "Images", ("Data/Images",)),
    ("databases_dir", "Databases", ("Data/Databases",)),
    ("cache_dir", "Cache", ("Cache",)),
    ("logs_dir", "Logs", ("Cache/Logs",)),
)

KNOWN_DIRS = tuple(key for key, _, _ in _KNOWN_DIR_INFOS)
"""The known directories' Paths.ini keys, in the specification's order."""

FOLDER_NAMES = {key: name for key, name, _ in _KNOWN_DIR_INFOS}
"""Each known directory's folder name under the base directory, by key."""

_PATHS_INI_NAME = "Paths.ini"
_PATHS_INI_KEYS = frozenset(("base_dir", *KNOWN_DIRS, "settings_file"))
_SETTINGS_FILE_NAME = "Settings.ini"
_LEGACY_SETTINGS_FILE = "Data/Settings.ini"
_LEGACY_BASE_DIR_NAME = "FS-UAE"
_WHDLOAD_FILES = ("WHDLoad.key", "WHDLoad.prefs")


class Lookup(StrEnum):
    """Which step of the lookup order gave the folder Paths.ini is in."""

    CHOSEN = "chosen"
    """A base directory chosen for the run (the product's option, or
    FS_UAE_BASE_DIR)."""
    PORTABLE = "portable"
    """The portable directory (a Portable.ini from the executable's
    directory upwards)."""
    DATA_DIR = "data_dir"
    """The per-user data directory."""


class PathsIniStatus(StrEnum):
    """What resolve() did with Paths.ini."""

    READ = "read"
    WRITTEN = "written"
    DETECTED = "detected"
    """Detection ran in memory, and nothing was written."""


class ErrorCode(StrEnum):
    NO_HOME_DIR = "no_home_dir"
    """The home directory was needed and its callback gave none."""
    NO_USER_LOCATIONS = "no_user_locations"
    """The per-user locations were needed and their callback gave none."""
    READ_PATHS_INI = "read_paths_ini"
    """Paths.ini exists but cannot be read."""
    INVALID_PATHS_INI = "invalid_paths_ini"
    """Paths.ini is invalid; it is left untouched and detection does not
    run."""
    WRITE_PATHS_INI = "write_paths_ini"
    CREATE_DIR = "create_dir"


@dataclass(frozen=True)
class Error:
    """An error, for the product to show and log."""

    code: ErrorCode
    message: str
    """The problem in English, without the path and the line."""
    path: str = ""
    """The file or directory the error is about (Paths.ini, or the known
    directory that could not be created), or empty."""
    line: int = 0
    """The line in Paths.ini, from 1, or 0 when the error is not about a
    line."""

    def __str__(self) -> str:
        if self.path and self.line:
            return f"{self.path}, line {self.line}: {self.message}"
        if self.path:
            return f"{self.path}: {self.message}"
        return self.message


@dataclass(frozen=True)
class UserLocations:
    """What resolve() needs from the user's profile in per-user mode."""

    data_dir: str
    """The default data directory, the same folder as SDL3's
    SDL_GetPrefPath("", "FS-UAE")."""
    documents_dir: str | None
    base_dir_files: list[str]
    """The base-dir files to look for, in order (FS-UAE Launcher's
    first)."""


@dataclass
class Input:
    """The input to resolve()."""

    exe_dir: str | None = None
    """The executable's directory, where the lookup for Portable.ini
    starts."""
    env_base_dir: str | None = None
    """FS_UAE_BASE_DIR's value; None or empty when it is not set."""
    base_dir_option: str | None = None
    """The product's own base directory option (FS-UAE Launcher's
    --base-dir=)."""
    allow_write: bool = True
    """Whether detection may write Paths.ini; when False it runs in
    memory."""
    timestamp: str = ""
    """When detection runs, for the comment header of a written
    Paths.ini."""
    get_home_dir: Callable[[], str | None] = field(
        default_factory=lambda: get_home_dir
    )
    """Called only when the home directory is needed."""
    get_user_locations: Callable[[], UserLocations | None] = field(
        default_factory=lambda: get_user_locations
    )
    """Called only in per-user mode, when neither a chosen nor a portable
    directory wins."""
    test_before_publish: Callable[[str], None] | None = None
    """For tests only: called with Paths.ini's path between detection and
    publication."""
    test_no_replace_rename_unsupported: bool = False
    """For tests only: makes the no-replace rename report that the file
    system lacks it."""


@dataclass
class Result:
    """What resolve() found. All paths are absolute; on failure only error
    is meaningful."""

    lookup: Lookup = Lookup.DATA_DIR
    paths_ini_status: PathsIniStatus = PathsIniStatus.READ
    paths_ini: str = ""
    """Paths.ini: the one read or written, or, when detected in memory,
    where it would be."""
    base_dir: str = ""
    directories: dict[str, str] = field(default_factory=dict)
    """Every known directory, by key, in the order of KNOWN_DIRS."""
    settings_file: str = ""
    error: Error | None = None


class _Failure(Exception):
    def __init__(self, error: Error) -> None:
        super().__init__(str(error))
        self.error = error


def _fail(
    code: ErrorCode, message: str, path: str = "", line: int = 0
) -> _Failure:
    return _Failure(Error(code, message, path, line))


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------


def is_separator(c: str, windows: bool = _WINDOWS) -> bool:
    """Whether c separates folders: / everywhere, and \\ on Windows (or with
    windows, to apply Windows' rule on another platform)."""
    return c == "/" or (windows and c == "\\")


def _is_absolute(path: str) -> bool:
    if (
        _WINDOWS
        and len(path) >= 3
        and path[0].isascii()
        and path[0].isalpha()
        and path[1] == ":"
        and is_separator(path[2])
    ):
        return True
    return path[:1] != "" and is_separator(path[0])


def _strip_trailing_separators(path: str) -> str:
    while len(path) > 1 and is_separator(path[-1]):
        if _WINDOWS and len(path) == 3 and path[1] == ":":
            break
        path = path[:-1]
    return path


def _parent(path: str) -> str | None:
    """The path without its last part, or None when it has none (the path
    is a root or one part)."""
    path = _strip_trailing_separators(path)
    end = len(path)
    while end > 0 and not is_separator(path[end - 1]):
        end -= 1
    if end == 0 or end == len(path):
        return None
    return _strip_trailing_separators(path[:end])


def _join(folder: str, relative: str) -> str:
    """Joins a relative path (with / or the platform's separator) to a
    folder; "." is the folder itself. On Windows, the relative path's /
    become \\."""
    if relative in (".", ""):
        return folder
    if folder and not is_separator(folder[-1]):
        folder += _SEPARATOR
    if _WINDOWS:
        relative = relative.replace("/", "\\")
    return folder + relative


def _make_relative(path: str, folder: str) -> str:
    """The path relative to the folder, with /, when it is the folder (".")
    or inside it; otherwise the path itself."""
    if path == folder:
        return "."
    n = len(folder)
    if path.startswith(folder) and len(path) > n + 1 and is_separator(path[n]):
        relative = path[n + 1 :]
        return relative.replace("\\", "/") if _WINDOWS else relative
    return path


# ---------------------------------------------------------------------------
# The file system
# ---------------------------------------------------------------------------


def _path_exists(path: str) -> bool:
    try:
        os.stat(path)
    except (OSError, ValueError):
        return False
    return True


def _is_dir(path: str) -> bool:
    return os.path.isdir(path)


def _is_file(path: str) -> bool:
    return os.path.isfile(path)


# For str.translate(): ASCII letters to lower case and nothing else, unlike
# str.lower().
ASCII_LOWER = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"
)


def _find_entry(folder: str, name: str, want_dir: bool) -> str | None:
    """The name, as the file system lists it, of the entry in the folder
    that matches the name without regard to (ASCII) case, and is a folder
    (want_dir) or a file. An exact match is preferred; otherwise the lowest
    name in byte order, so that the choice does not depend on the listing's
    order."""
    try:
        entries = os.listdir(folder)
    except (OSError, ValueError):
        return None
    lower_name = name.translate(ASCII_LOWER)
    is_type = _is_dir if want_dir else _is_file
    matches = [
        entry
        for entry in entries
        if entry.translate(ASCII_LOWER) == lower_name
        and is_type(_join(folder, entry))
    ]
    if name in matches:
        return name
    # Code point order is UTF-8's byte order.
    return min(matches, default=None)


def _find_relative(folder: str, relative: str, want_dir: bool) -> str | None:
    """A relative path (with /) under the folder, each part matched as
    _find_entry() does, as the file system lists it, with /."""
    parts = relative.split("/")
    found: list[str] = []
    for i, part in enumerate(parts):
        last = i == len(parts) - 1
        entry = _find_entry(folder, part, want_dir or not last)
        if entry is None:
            return None
        found.append(entry)
        folder = _join(folder, entry)
    return "/".join(found)


def _make_dirs(path: str) -> tuple[str, str] | None:
    """Creates a directory and its missing parents. On failure, returns the
    directory that could not be created and the system's reason."""
    partial = _strip_trailing_separators(path)
    # Each prefix that ends before a separator, then the whole path.
    for i in range(1, len(partial) + 1):
        if i < len(partial) and not is_separator(partial[i]):
            continue
        prefix = partial[:i]
        if _is_dir(prefix):
            continue
        try:
            os.mkdir(prefix)
        except OSError as e:
            # Another process may have made it meanwhile.
            if _is_dir(prefix):
                continue
            if _path_exists(prefix):
                return prefix, "a file is in the way"
            return prefix, e.strerror or str(e)
    return None


def _remove_file(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


class _RenameUnsupported(Exception):
    """The file system (or the platform) has no no-replace rename."""


# How file systems without it (FAT and exFAT on some systems) and kernels
# refuse it.
_UNSUPPORTED_ERRNOS = frozenset(
    (errno.EINVAL, errno.ENOTSUP, errno.EOPNOTSUPP, errno.EPERM, errno.ENOSYS)
)


def _rename_no_replace(source: str, destination: str) -> bool:
    """Renames a file unless the destination exists: True when renamed,
    False when the destination exists. Raises _RenameUnsupported or
    OSError."""
    try:
        if _WINDOWS:
            # Does not replace, on every file system (FAT and exFAT
            # included).
            os.rename(source, destination)
        else:
            os.link(source, destination)
    except FileExistsError:
        return False
    except OSError as e:
        if not _WINDOWS and e.errno in _UNSUPPORTED_ERRNOS:
            raise _RenameUnsupported() from e
        raise
    if not _WINDOWS:
        _remove_file(source)
    return True


def _publish(temp: str, paths_ini: str, no_replace_unsupported: bool) -> bool:
    """Moves the temporary file to Paths.ini unless Paths.ini exists: True
    when moved, False when it exists. Raises OSError."""
    if not no_replace_unsupported:
        try:
            return _rename_no_replace(temp, paths_ini)
        except _RenameUnsupported:
            pass
    # Two products detecting at the same moment may both write here, and
    # the last one stays; detection on the same tree gives the same values,
    # so only the comment header differs.
    if _path_exists(paths_ini):
        return False
    os.replace(temp, paths_ini)
    return True


# ---------------------------------------------------------------------------
# Resolve
# ---------------------------------------------------------------------------


def _parse_paths_ini(data: bytes, paths_ini: str) -> dict[str, str]:
    """The values in Paths.ini's [paths] section that are read."""

    def invalid(line: int, message: str) -> _Failure:
        return _fail(ErrorCode.INVALID_PATHS_INI, message, paths_ini, line)

    nul = data.find(b"\0")
    try:
        text = data.decode("UTF-8")
    except UnicodeDecodeError as e:
        if nul == -1 or e.start < nul:
            line = data.count(b"\n", 0, e.start) + 1
            raise invalid(line, "it is not UTF-8 text")
    if nul != -1:
        raise invalid(data.count(b"\n", 0, nul) + 1, "it has a NUL byte")
    values: dict[str, str] = {}
    in_paths = False
    for number, line in enumerate(text.removeprefix("\ufeff").split("\n"), 1):
        line = line.removesuffix("\r").strip(" \t")
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            in_paths = line[1:-1].strip(" \t") == "paths"
            continue
        key, equals, value = line.partition("=")
        key = key.strip(" \t")
        if line.startswith("[") or not equals or not key:
            raise invalid(
                number,
                "the line is not a section header, key = value or a comment",
            )
        # Unknown keys and other sections are for other versions and
        # products.
        if not in_paths or key not in _PATHS_INI_KEYS:
            continue
        if key in values:
            raise invalid(number, f"{key} is there twice")
        value = value.strip(" \t")
        if not value:
            raise invalid(number, f"{key} has no value")
        values[key] = value
    if "base_dir" not in values:
        raise _fail(
            ErrorCode.INVALID_PATHS_INI,
            "it has no base_dir in [paths]",
            paths_ini,
        )
    return values


def _detect_value(
    base_dir: str, legacy: tuple[str, ...], name: str, want_dir: bool
) -> str | None:
    """The value for a known directory or the settings file in a legacy
    base directory: the first of its legacy locations, then its new name,
    that exists there (names matched without regard to case), unless that
    is exactly the new name."""
    for candidate in (*legacy, name):
        found = _find_relative(base_dir, candidate, want_dir)
        if found is not None:
            return None if found == name else found
    return None


def _has_whdload_files(base_dir: str) -> bool:
    return any(
        _find_entry(base_dir, name, False) is not None
        for name in _WHDLOAD_FILES
    )


class _Resolver:
    def __init__(self, input: Input) -> None:
        self.input = input
        self.result = Result()
        self.home_dir: str | None = None
        self.home_dir_looked_up = False
        self.locations: UserLocations | None = None
        # The folder Paths.ini is in.
        self.folder = ""
        # What detection found: the legacy base directory (empty when
        # none), and the base-dir file that named it (empty when none did).
        self.legacy_base_dir = ""
        self.legacy_source = ""
        # Paths.ini's values as they are written: relative (with /) or
        # absolute; known directories and settings_file only when listed.
        self.values: dict[str, str] = {}

    def get_home_dir(self) -> str:
        if not self.home_dir_looked_up:
            self.home_dir_looked_up = True
            home_dir = self.input.get_home_dir()
            if home_dir:
                self.home_dir = _strip_trailing_separators(home_dir)
        if self.home_dir is None:
            raise _fail(
                ErrorCode.NO_HOME_DIR, "the home directory was not found"
            )
        return self.home_dir

    def resolve_value(self, base: str, value: str) -> str:
        """A path from Paths.ini made absolute: ~/ is under the home
        directory, a relative path under the base folder."""
        if value[:1] == "~" and (len(value) == 1 or is_separator(value[1])):
            return _join(self.get_home_dir(), value[2:] or ".")
        if _is_absolute(value):
            return value
        return _join(base, value)

    def resolve_values(self) -> None:
        result = self.result
        result.base_dir = _strip_trailing_separators(
            self.resolve_value(self.folder, self.values["base_dir"])
        )
        for key, folder_name, _ in _KNOWN_DIR_INFOS:
            value = self.values.get(key, folder_name)
            result.directories[key] = self.resolve_value(
                result.base_dir, value
            )
        result.settings_file = self.resolve_value(
            result.base_dir,
            self.values.get("settings_file", _SETTINGS_FILE_NAME),
        )

    def read_paths_ini(self) -> None:
        paths_ini = self.result.paths_ini
        try:
            with open(paths_ini, "rb") as f:
                data = f.read()
        except OSError as e:
            raise _fail(
                ErrorCode.READ_PATHS_INI,
                f"could not open it: {e.strerror or e}",
                paths_ini,
            )
        self.values = _parse_paths_ini(data, paths_ini)
        self.resolve_values()
        self.result.paths_ini_status = PathsIniStatus.READ

    def read_base_dir_file(self, file: str) -> str | None:
        """The path a base-dir file names: its contents without surrounding
        white space, where ~/ or $HOME/ is the home directory. Only an
        absolute path counts."""
        if not _is_file(file):
            return None
        try:
            with open(file, "rb") as f:
                data = f.read()
            text = data.removeprefix(b"\xef\xbb\xbf").decode("UTF-8")
        except (OSError, UnicodeDecodeError):
            return None
        path = text.strip(" \t\r\n")
        rest = None
        if path[:1] == "~" and path[1:2] in ("/", "\\"):
            rest = path[2:]
        elif path[:5].translate(ASCII_LOWER) == "$home" and path[5:6] in (
            "/",
            "\\",
        ):
            rest = path[6:]
        if rest is not None:
            return _join(self.get_home_dir(), rest)
        # REVIEW: a relative path in a base-dir file is ignored; the
        # products took it relative to their working directory.
        return path if _is_absolute(path) else None

    def find_legacy_base_dir(self) -> None:
        """Finds the legacy base directory in per-user mode: the folder a
        base-dir file names, ~/FS-UAE or Documents/FS-UAE, the first that
        exists."""
        assert self.locations is not None
        for file in self.locations.base_dir_files:
            path = self.read_base_dir_file(file)
            if path is not None and _is_dir(path):
                self.legacy_base_dir = path
                self.legacy_source = file
                return
        home_dir = self.get_home_dir()
        for candidate in (home_dir, self.locations.documents_dir):
            if not candidate:
                continue
            path = _join(candidate, _LEGACY_BASE_DIR_NAME)
            if _is_dir(path):
                self.legacy_base_dir = path
                return

    def detect(self) -> None:
        self.values = {}
        # A chosen or portable directory is the legacy base directory
        # itself.
        if self.result.lookup == Lookup.DATA_DIR:
            self.find_legacy_base_dir()
        if not self.legacy_base_dir:
            self.values["base_dir"] = "."
            return
        base_dir = self.legacy_base_dir
        self.values["base_dir"] = _make_relative(base_dir, self.folder)
        for key, folder_name, legacy in _KNOWN_DIR_INFOS:
            if key == "whdload_dir" and _has_whdload_files(base_dir):
                self.values[key] = "."
                continue
            value = _detect_value(base_dir, legacy, folder_name, True)
            if value is not None:
                self.values[key] = value
        value = _detect_value(
            base_dir, (_LEGACY_SETTINGS_FILE,), _SETTINGS_FILE_NAME, False
        )
        if value is not None:
            self.values["settings_file"] = value

    def write_header(self) -> str:
        lines = [
            "# Where FS-UAE, FS-UAE 3 and FS-UAE Launcher find their"
            " directories.",
            "#",
        ]
        if self.input.timestamp:
            lines.append(
                f"# Written by directory detection on {self.input.timestamp}."
            )
        else:
            lines.append("# Written by directory detection.")
        if self.result.lookup == Lookup.PORTABLE:
            lines.append(
                "# It looked for the directories in this portable directory."
            )
        elif not self.legacy_base_dir:
            lines.append(
                "# It found no legacy base directory, so the directories"
                " are in this folder."
            )
        elif self.legacy_source:
            lines.append(
                f"# It found the legacy base directory {self.legacy_base_dir},"
            )
            lines.append(f"# named in {self.legacy_source}.")
        else:
            lines.append(
                f"# It found the legacy base directory {self.legacy_base_dir}."
            )
        lines += [
            "#",
            "# A directory not listed here is the folder of its usual name"
            " in base_dir.",
            "# Delete this file to run directory detection again.",
            "",
        ]
        return "".join(line + "\n" for line in lines)

    def contents(self) -> bytes:
        text = self.write_header()
        text += "[paths]\n"
        text += f"base_dir = {self.values['base_dir']}\n"
        for key in KNOWN_DIRS:
            if key in self.values:
                text += f"{key} = {self.values[key]}\n"
        if "settings_file" in self.values:
            text += f"settings_file = {self.values['settings_file']}\n"
        return text.encode("UTF-8")

    def write_paths_ini(self) -> None:
        """Publishes the detected Paths.ini so that the first writer wins:
        written to a temporary file in the same folder, then moved into
        place only if Paths.ini does not exist. If another product got
        there first, its Paths.ini is read instead."""
        paths_ini = self.result.paths_ini
        failed = _make_dirs(self.folder)
        if failed is not None:
            raise _fail(
                ErrorCode.WRITE_PATHS_INI,
                f"could not create the folder {failed[0]}: {failed[1]}",
                paths_ini,
            )
        temp = _join(self.folder, f"{_PATHS_INI_NAME}.{os.getpid()}.tmp")
        try:
            with open(temp, "wb") as f:
                f.write(self.contents())
                f.flush()
                os.fsync(f.fileno())
        except OSError as e:
            _remove_file(temp)
            raise _fail(
                ErrorCode.WRITE_PATHS_INI,
                f"could not write {temp}: {e.strerror or e}",
                paths_ini,
            )

        if self.input.test_before_publish is not None:
            self.input.test_before_publish(paths_ini)
        try:
            published = _publish(
                temp, paths_ini, self.input.test_no_replace_rename_unsupported
            )
        except OSError as e:
            _remove_file(temp)
            raise _fail(
                ErrorCode.WRITE_PATHS_INI,
                f"could not move {temp} into place: {e.strerror or e}",
                paths_ini,
            )
        if not published:
            _remove_file(temp)
            self.read_paths_ini()

    def find_portable_dir(self) -> str | None:
        """The closest directory with a Portable.ini, from the executable's
        directory upwards."""
        path: str | None = self.input.exe_dir
        if not path:
            return None
        path = _strip_trailing_separators(path)
        while path is not None:
            if _path_exists(_join(path, "Portable.ini")):
                return path
            path = _parent(path)
        return None

    def find_folder(self) -> None:
        """Finds the folder Paths.ini is in by the lookup order. The
        per-user locations are looked up only in the last step, so that a
        chosen or portable run never touches the user's profile."""
        chosen = self.input.base_dir_option or self.input.env_base_dir
        if chosen:
            # REVIEW: a relative chosen base directory is used as it is,
            # relative to the working directory, so the result's paths are
            # then relative too.
            self.use_folder(Lookup.CHOSEN, chosen)
            return
        portable_dir = self.find_portable_dir()
        if portable_dir is not None:
            self.use_folder(Lookup.PORTABLE, portable_dir)
            return
        locations = self.input.get_user_locations()
        if locations is None or not locations.data_dir:
            raise _fail(
                ErrorCode.NO_USER_LOCATIONS,
                "the per-user data directory was not found",
            )
        self.locations = locations
        self.use_folder(Lookup.DATA_DIR, locations.data_dir)

    def use_folder(self, lookup: Lookup, folder: str) -> None:
        self.result.lookup = lookup
        self.folder = _strip_trailing_separators(folder)
        if lookup != Lookup.DATA_DIR:
            self.legacy_base_dir = self.folder

    def resolve(self) -> None:
        result = self.result
        self.find_folder()
        result.paths_ini = _join(self.folder, _PATHS_INI_NAME)
        if _path_exists(result.paths_ini):
            self.read_paths_ini()
            return
        self.detect()
        self.resolve_values()
        # Detection on a chosen base directory never writes.
        if not self.input.allow_write or result.lookup == Lookup.CHOSEN:
            result.paths_ini_status = PathsIniStatus.DETECTED
            return
        result.paths_ini_status = PathsIniStatus.WRITTEN
        self.write_paths_ini()


def resolve(input: Input) -> Result:
    """Finds Paths.ini, reads it or runs directory detection, and resolves
    the directories.

    Creates the folder Paths.ini is in when it writes Paths.ini, and
    nothing else; the known directories are created by
    create_startup_dirs() and create_dir(). On failure, the result's error
    says why.
    """
    resolver = _Resolver(input)
    try:
        resolver.resolve()
    except _Failure as failure:
        return Result(error=failure.error)
    return resolver.result


STARTUP_DIRS = (
    "roms_dir",
    "configurations_dir",
    "floppies_dir",
    "hard_drives_dir",
    "cdroms_dir",
    "plugins_dir",
)
"""The directories created at startup: the ones users are told to add files
to."""


def create_dir(result: Result, key: str) -> Error | None:
    """Creates one known directory, with missing parents, when it is first
    used. Returns the error, with the known directory as its path, on
    failure."""
    path = result.directories[key]
    failed = _make_dirs(path)
    if failed is None:
        return None
    return Error(
        ErrorCode.CREATE_DIR,
        f"could not create {failed[0]}: {failed[1]}",
        path,
    )


def create_startup_dirs(result: Result) -> Error | None:
    """Creates STARTUP_DIRS, with missing parents, wherever the result puts
    them. Returns the first error on failure."""
    for key in STARTUP_DIRS:
        error = create_dir(result, key)
        if error is not None:
            return error
    return None


# ---------------------------------------------------------------------------
# The per-user locations
# ---------------------------------------------------------------------------


if sys.platform == "win32":
    import ctypes
    import uuid

    class _GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", ctypes.c_uint32),
            ("Data2", ctypes.c_uint16),
            ("Data3", ctypes.c_uint16),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    _FOLDERID_PROFILE = "5e6c858f-0e22-4760-9afe-ea3317b67173"
    _FOLDERID_ROAMING_APP_DATA = "3eb685db-65f9-4cf6-a03a-e3ef65729f3d"
    _FOLDERID_LOCAL_APP_DATA = "f1b32785-6fba-4fcf-9d55-7b8e7f157091"
    _FOLDERID_DOCUMENTS = "fdd39ad0-238f-46af-adb4-6c85480369c7"

    def get_known_folder(folder_id: str) -> str | None:
        """A known folder's path (Windows only), without KF_FLAG_CREATE:
        nothing is created."""
        id = uuid.UUID(folder_id)
        guid = _GUID(
            id.time_low,
            id.time_mid,
            id.time_hi_version,
            (ctypes.c_ubyte * 8)(*id.bytes[8:]),
        )
        get_path = ctypes.windll.shell32.SHGetKnownFolderPath
        get_path.argtypes = [
            ctypes.POINTER(_GUID),
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_wchar_p),
        ]
        get_path.restype = ctypes.c_long
        path = ctypes.c_wchar_p()
        result = get_path(ctypes.byref(guid), 0, None, ctypes.byref(path))
        try:
            return path.value if result == 0 and path.value else None
        finally:
            ctypes.windll.ole32.CoTaskMemFree(path)


def get_home_dir(environ: Mapping[str, str] | None = None) -> str | None:
    """The home directory, creating nothing: HOME on POSIX systems, the
    profile folder on Windows. environ (POSIX systems only) replaces
    os.environ for tests."""
    if sys.platform == "win32":
        return get_known_folder(_FOLDERID_PROFILE)
    if environ is None:
        environ = os.environ
    return environ.get("HOME") or None


def _get_data_dir(environ: Mapping[str, str], home_dir: str) -> str:
    """The default data directory as SDL_GetPrefPath("", "FS-UAE") makes
    it: /FS-UAE appended to XDG_DATA_HOME whenever it is set, also when it
    is relative or empty, else ~/.local/share/FS-UAE."""
    value = environ.get("XDG_DATA_HOME")
    if value is None:
        return _join(home_dir, ".local/share/FS-UAE")
    return _join(_strip_trailing_separators(value or "/"), "FS-UAE")


def _get_config_dir(environ: Mapping[str, str], home_dir: str) -> str:
    """The user config directory as GLib (FS-UAE 3) and xdg-user-dir take
    it: XDG_CONFIG_HOME when it is not empty, also when it is relative, else
    ~/.config."""
    value = environ.get("XDG_CONFIG_HOME")
    if value:
        return _strip_trailing_separators(value)
    return _join(home_dir, ".config")


def _get_documents_dir(environ: Mapping[str, str], home_dir: str) -> str:
    """Documents as xdg-user-dir gives it, or the home directory, which it
    gives without one (or which FS-UAE Launcher has always taken without
    xdg-user-dir)."""
    try:
        process = subprocess.run(
            ["xdg-user-dir", "DOCUMENTS"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=dict(environ),
            check=True,
        )
        path = process.stdout.decode("UTF-8").strip()
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return home_dir
    return _strip_trailing_separators(path) if path else home_dir


def get_user_locations(
    environ: Mapping[str, str] | None = None,
) -> UserLocations | None:
    """The per-user locations from the real environment, creating nothing.
    environ (POSIX systems only) replaces os.environ for tests."""
    if sys.platform == "win32":
        roaming = get_known_folder(_FOLDERID_ROAMING_APP_DATA)
        local = get_known_folder(_FOLDERID_LOCAL_APP_DATA)
        if roaming is None or local is None:
            return None
        # FS-UAE Launcher's base-dir files are in Roaming, FS-UAE 3's
        # (GLib's user config directory) in Local.
        return UserLocations(
            data_dir=_join(roaming, "FS-UAE"),
            documents_dir=get_known_folder(_FOLDERID_DOCUMENTS),
            base_dir_files=[
                _join(roaming, "fs-uae-launcher/base-dir"),
                _join(roaming, "fs-uae/base-dir"),
                _join(local, "fs-uae/base-dir"),
            ],
        )
    if environ is None:
        environ = os.environ
    home_dir = get_home_dir(environ)
    if home_dir is None:
        return None
    home_dir = _strip_trailing_separators(home_dir)
    if sys.platform == "darwin":
        data_dir = _join(home_dir, "Library/Application Support/FS-UAE")
        documents_dir = _join(home_dir, "Documents")
        config_dir = _join(home_dir, "Library/Preferences")
    else:
        data_dir = _get_data_dir(environ, home_dir)
        config_dir = _get_config_dir(environ, home_dir)
        documents_dir = _get_documents_dir(environ, home_dir)
    return UserLocations(
        data_dir=data_dir,
        documents_dir=documents_dir,
        base_dir_files=[
            _join(config_dir, "fs-uae-launcher/base-dir"),
            _join(config_dir, "fs-uae/base-dir"),
        ],
    )
