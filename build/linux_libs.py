"""The libraries the Linux download must not bundle.

PyInstaller bundles every library the program and its Qt plugins need, from
the build machine (Ubuntu 22.04 or 24.04), except glibc and the GL
libraries. Some of the libraries it bundles are the user's display server's
client libraries, which the user's system also loads, in its own version,
through the libraries PyInstaller leaves out. The two versions then meet in
one process. libxkbcommon.so.0 and libxkbcommon-x11.so.0, for example, must
be the same version: Qt's xcb plugin needs both, PyInstaller bundled the
first (the build machine had no libxkbcommon-x11 for it to bundle), and the
Launcher crashed on the first key press on systems with a newer
libxkbcommon-x11.

The libraries on the exclusion lists are removed from the build, so that
they come from the user's system, as the ones they work with do: EXCLUDED is
the same list as FS-UAE's dists' (od-fs/build/dist/linux_libs.py), and
EXCLUDED_FOR_GTK adds GTK 3 and the libraries Qt shares with it. Then the
libraries that nothing left in the build needs are removed too
(remove_unneeded): the ones that only the removed libraries needed, which
depend on the build machine.
"""

import fnmatch
import os
import re
import struct

# Libraries that must come from the user's system, by the name before ".so"
# in their soname (shell patterns, case-sensitive).
EXCLUDED = [
    # glibc
    "libc",
    "libm",
    "libdl",
    "libpthread",
    "librt",
    "libresolv",
    "libutil",
    "libanl",
    "libmvec",
    "ld-linux*",
    # The C++ and GCC runtime libraries, which must match (or be newer than)
    # the system's glibc
    "libstdc++",
    "libgcc_s",
    # GL, EGL, GLX and GLES (the system's drivers, with vendor libraries
    # such as libEGL_mesa)
    "libGL",
    "libGLX*",
    "libGLdispatch",
    "libOpenGL",
    "libEGL*",
    "libGLES*",
    # X11, xcb and Wayland (the display server's client libraries)
    "libX*",
    "libxcb*",
    "libxkbcommon*",
    "libwayland-*",
    "libdecor-*",
    # Audio: ALSA, PulseAudio, PipeWire and JACK (the sound server's client
    # libraries)
    "libasound",
    "libpulse*",
    "libpipewire-*",
    "libjack*",
    # D-Bus, udev, DRM and GBM
    "libdbus-1",
    "libudev",
    "libdrm*",
    "libgbm",
]

# GTK 3, which Qt's gtk3 platform theme (GNOME and the other GTK desktops:
# GTK's file dialogs, font and colours) uses from the user's system, and the
# libraries GTK shares with Qt, which must then come from the system too: a
# system GTK needs the system's glib and fontconfig, and does not load with
# older ones. Without GTK 3 on the system, the plugin does not load, and Qt
# uses its gnome theme instead.
EXCLUDED_FOR_GTK = [
    "libgtk-3",
    "libgdk-3",
    "libgdk_pixbuf-2.0",
    "libatk-1.0",
    "libatk-bridge-2.0",
    "libatspi",
    "libpango-1.0",
    "libpangocairo-1.0",
    "libpangoft2-1.0",
    "libcairo",
    "libcairo-gobject",
    "libharfbuzz*",
    "libglib-2.0",
    "libgobject-2.0",
    "libgio-2.0",
    "libgmodule-2.0",
    "libgthread-2.0",
    "libpcre2-*",
    "libfontconfig",
    "libfreetype",
]

# The folders, relative to _internal, where PyInstaller puts the libraries
# it bundles. Not the Qt plugins' folders: a plugin's name can match a
# pattern (libdrm-egl-server.so).
LIBRARY_DIRS = [".", os.path.join("PyQt6", "Qt6", "lib")]

# A private copy of a library in a Python wheel, renamed by auditwheel with
# a hash (libxcb-cbbede0a.so.1.1.0 in pillow.libs). Only the wheel's own
# extensions load it, so it cannot meet the system's copy, and it stays.
_WHEEL_COPY = re.compile(r"-[0-9a-f]{8}\.so(\.|$)")

# Bundled files that are loaded without anything needing them (DT_NEEDED):
# Python's library, which the bootloader loads, and the Python extension
# modules, which Python imports.
_LOADED_BY_NAME = re.compile(r"^libpython|\.cpython-|\.abi3\.so$")


def is_excluded(name: str) -> bool:
    """Whether a library (by file name, e.g. libGL.so.1) must come from the
    user's system."""
    if ".so" not in name or _WHEEL_COPY.search(name):
        return False
    stem = name.split(".so", 1)[0]
    return any(
        fnmatch.fnmatchcase(stem, pattern)
        for pattern in EXCLUDED + EXCLUDED_FOR_GTK
    )


def remove_excluded(internal_dir: str) -> list[str]:
    """Removes the excluded libraries from a PyInstaller build's _internal
    folder, and returns their paths relative to it."""
    removed = []
    for path, relative_path in _libraries(internal_dir):
        if is_excluded(os.path.basename(path)):
            os.remove(path)
            removed.append(relative_path)
    return removed


def remove_unneeded(internal_dir: str) -> list[str]:
    """Removes the libraries in a PyInstaller build's _internal folder that
    no ELF file in the build (in _internal or next to it, as the executable)
    needs, until none is left, and returns their paths relative to
    _internal."""
    removed = []
    while True:
        needed = _needed_in(os.path.dirname(internal_dir))
        unneeded = [
            (path, relative_path)
            for path, relative_path in _libraries(internal_dir)
            if os.path.basename(path) not in needed
            and not _LOADED_BY_NAME.search(os.path.basename(path))
        ]
        if not unneeded:
            return removed
        for path, relative_path in unneeded:
            os.remove(path)
            removed.append(relative_path)


def _libraries(internal_dir: str) -> list[tuple[str, str]]:
    """The libraries in the library folders, which may be removed: (path,
    path relative to _internal). Not links (PyInstaller's links to wheels'
    private copies) or private copies."""
    libraries = []
    for library_dir in LIBRARY_DIRS:
        dir = os.path.join(internal_dir, library_dir)
        if not os.path.isdir(dir):
            continue
        for name in sorted(os.listdir(dir)):
            path = os.path.join(dir, name)
            if (
                ".so" not in name
                or os.path.islink(path)
                or not os.path.isfile(path)
                or _WHEEL_COPY.search(name)
            ):
                continue
            relative_path = os.path.normpath(os.path.join(library_dir, name))
            libraries.append((path, relative_path))
    return libraries


def _needed_in(root: str) -> set[str]:
    """The sonames that the ELF files under root need (DT_NEEDED)."""
    needed: set[str] = set()
    for dir, _, names in os.walk(root):
        for name in names:
            path = os.path.join(dir, name)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            needed.update(read_needed(path))
    return needed


# --------------------------------------------------------------------------
# ELF reading, as in FS-UAE's od-fs/build/dist/linux_libs.py: the dynamic
# section is found through the section headers, which strip keeps.

_DT_NULL = 0
_DT_NEEDED = 1
_SHT_DYNAMIC = 6


def read_needed(path: str) -> list[str]:
    """The libraries an ELF file needs (DT_NEEDED), or [] if the file is not
    an ELF file with a dynamic section."""
    with open(path, "rb") as f:
        if f.read(4) != b"\x7fELF":
            return []
        data = b"\x7fELF" + f.read()
    elf_class, byte_order = data[4], data[5]
    if elf_class not in (1, 2) or byte_order not in (1, 2):
        return []
    end = "<" if byte_order == 1 else ">"
    try:
        if elf_class == 2:
            shoff = struct.unpack_from(end + "Q", data, 40)[0]
            shentsize, shnum = struct.unpack_from(end + "HH", data, 58)
            section_format = end + "IIQQQQIIQQ"
            dynamic_format = end + "qQ"
        else:
            shoff = struct.unpack_from(end + "I", data, 32)[0]
            shentsize, shnum = struct.unpack_from(end + "HH", data, 46)
            section_format = end + "IIIIIIIIII"
            dynamic_format = end + "iI"
        # (type, offset, size, link) of each section.
        sections = []
        for i in range(shnum):
            fields = struct.unpack_from(
                section_format, data, shoff + i * shentsize
            )
            sections.append((fields[1], fields[4], fields[5], fields[6]))
        for kind, offset, size, link in sections:
            if kind != _SHT_DYNAMIC:
                continue
            _, strtab_offset, strtab_size, _ = sections[link]
            strtab = data[strtab_offset : strtab_offset + strtab_size]
            entry_size = struct.calcsize(dynamic_format)
            needed = []
            for entry_offset in range(
                offset, offset + size - entry_size + 1, entry_size
            ):
                tag, value = struct.unpack_from(
                    dynamic_format, data, entry_offset
                )
                if tag == _DT_NULL:
                    break
                if tag == _DT_NEEDED:
                    name_end = strtab.index(b"\0", value)
                    needed.append(strtab[value:name_end].decode())
            return needed
    except (struct.error, IndexError, ValueError, UnicodeDecodeError):
        return []
    return []
