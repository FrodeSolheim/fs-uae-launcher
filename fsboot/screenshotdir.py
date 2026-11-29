"""The default screenshots directory.

Where taken screenshots go when screenshots_output_dir is not set, as
"Data directory and Paths.ini.md" in FS-UAE 5's od-fs/Docs/Development
specifies (Taken screenshots): FS-UAE in the user's Pictures folder, or
Pictures/FS-UAE in the home directory when the platform gives no Pictures
folder or gives the home directory itself. The same rule as FS-UAE's
fsemu-screenshotdir and FS-UAE 3's. Standard library only; nothing is
created.
"""

import os
import subprocess
import sys
from collections.abc import Mapping

from fsboot import directories
from fsboot.directories import ASCII_LOWER, is_separator

_WINDOWS = sys.platform == "win32"
_NAME = "FS-UAE"
_FOLDERID_PICTURES = "33e28130-4e1e-4676-835a-98395c3bc3bb"


# Not directories' rule: on Windows, only a drive or a UNC path (two
# separators) counts as absolute here, as in FS-UAE's and FS-UAE 3's.
def _is_absolute(path: str, windows: bool) -> bool:
    if windows:
        if len(path) >= 2 and all(is_separator(c, True) for c in path[:2]):
            return True
        return (
            len(path) >= 3
            and path[0].isascii()
            and path[0].isalpha()
            and path[1] == ":"
            and is_separator(path[2], True)
        )
    return path.startswith("/")


def _elements(path: str, windows: bool) -> list[str]:
    """The path's elements, without empty and . elements. .. is kept."""
    if windows:
        path = path.replace("\\", "/").translate(ASCII_LOWER)
    return [e for e in path.split("/") if e not in ("", ".")]


def _join(folder: str, *names: str, windows: bool) -> str:
    """One separator where the parts meet, reusing one the folder ends
    with, as FS-UAE's and FS-UAE 3's do here (directories' _join keeps
    repeated trailing separators)."""
    separator = "\\" if windows else "/"
    root = 2 if windows and folder[:2] in ("//", "\\\\") else 1
    while len(folder) > root and is_separator(folder[-1], windows):
        separator = folder[-1]
        folder = folder[:-1]
    for name in names:
        if not is_separator(folder[-1], windows):
            folder += separator
        folder += name
    return folder


def get_default_screenshots_dir_for(
    pictures_dir: str | None,
    home_dir: str | None,
    name: str = _NAME,
    windows: bool = _WINDOWS,
) -> str | None:
    """The default screenshots directory for the Pictures folder and the
    home directory given (None when missing). None when there is neither a
    Pictures folder nor a home directory. Looks nothing up on disk."""
    has_pictures = bool(pictures_dir) and _is_absolute(pictures_dir, windows)
    if (
        has_pictures
        and home_dir is not None
        and _elements(pictures_dir, windows) == _elements(home_dir, windows)
    ):
        has_pictures = False
    if has_pictures:
        return _join(pictures_dir, name, windows=windows)
    if not home_dir:
        return None
    return _join(home_dir, "Pictures", name, windows=windows)


def get_pictures_dir(environ: Mapping[str, str] | None = None) -> str | None:
    """The user's Pictures folder, or None when the platform gives none:
    xdg-user-dir PICTURES on Linux (None when it is missing or fails), the
    Pictures known folder on Windows, ~/Pictures on macOS. environ (POSIX
    systems only) replaces os.environ for tests."""
    if sys.platform == "win32":
        return directories.get_known_folder(_FOLDERID_PICTURES)
    if environ is None:
        environ = os.environ
    if sys.platform == "darwin":
        home_dir = directories.get_home_dir(environ)
        return os.path.join(home_dir, "Pictures") if home_dir else None
    try:
        process = subprocess.run(
            ["xdg-user-dir", "PICTURES"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=dict(environ),
            check=True,
        )
        path = process.stdout.decode("UTF-8").rstrip("\n")
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return None
    return path or None


def get_default_screenshots_dir(
    environ: Mapping[str, str] | None = None,
) -> str | None:
    """The default screenshots directory from the real environment (see
    get_pictures_dir() for environ), not created."""
    return get_default_screenshots_dir_for(
        get_pictures_dir(environ), directories.get_home_dir(environ)
    )
