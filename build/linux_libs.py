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

The libraries on the exclusion list (EXCLUDED, the same list as FS-UAE's
dists in od-fs/build/dist/linux_libs.py) are removed from the build, so that
they come from the user's system, as the ones they work with do.
"""

import fnmatch
import os
import re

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

# The folders, relative to _internal, where PyInstaller puts the libraries
# it bundles. Not the Qt plugins' folders: a plugin's name can match a
# pattern (libdrm-egl-server.so).
LIBRARY_DIRS = [".", os.path.join("PyQt6", "Qt6", "lib")]

# A private copy of a library in a Python wheel, renamed by auditwheel with
# a hash (libxcb-cbbede0a.so.1.1.0 in pillow.libs). Only the wheel's own
# extensions load it, so it cannot meet the system's copy, and it stays.
_WHEEL_COPY = re.compile(r"-[0-9a-f]{8}\.so(\.|$)")


def is_excluded(name: str) -> bool:
    """Whether a library (by file name, e.g. libGL.so.1) must come from the
    user's system."""
    if ".so" not in name or _WHEEL_COPY.search(name):
        return False
    stem = name.split(".so", 1)[0]
    return any(fnmatch.fnmatchcase(stem, pattern) for pattern in EXCLUDED)


def remove_excluded(internal_dir: str) -> list[str]:
    """Removes the excluded libraries from a PyInstaller build's _internal
    folder, and returns their paths relative to it."""
    removed = []
    for library_dir in LIBRARY_DIRS:
        dir = os.path.join(internal_dir, library_dir)
        if not os.path.isdir(dir):
            continue
        for name in sorted(os.listdir(dir)):
            path = os.path.join(dir, name)
            if os.path.isdir(path) and not os.path.islink(path):
                continue
            if is_excluded(name):
                os.remove(path)
                removed.append(
                    os.path.normpath(os.path.join(library_dir, name))
                )
    return removed
