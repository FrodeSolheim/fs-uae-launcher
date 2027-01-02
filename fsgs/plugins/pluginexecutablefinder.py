import os
import platform
from os import path

import fsboot
from fsbc.system import System

X86_MACHINES = ["x86", "i386", "i486", "i586", "i686"]
X86_64_MACHINES = ["x86_64", "x86-64", "amd64"]
X86_ANY_MACHINES = X86_MACHINES + X86_64_MACHINES
# Linux reports aarch64, macOS arm64.
ARM64_MACHINES = ["aarch64", "arm64"]

# Mapping between executable name and plugin, for the emulators that are
# plugins. FS-UAE is not a plugin (see fs_uae_3_executables).
known_executables = {
    "dosbox": "DOSBox",
    "dosbox-staging": "DOSBox-Staging",
    "fs-fuse": "FS-Fuse",
    "fuse": "Fuse",
    "hatari": "Hatari",
    "mame": "MAME",
    "mednafen": "Mednafen",
    "x64sc": "Vice",
}

# FS-UAE 3's programs, found only in the launcher's own installation (and in
# development mode in the sibling project folders), not as plugins. Each
# with the names to look for, in order, in each place: the -3 suffix where
# FS-UAE 3 can be installed next to FS-UAE 5 (a system package that installs
# /usr/bin/fs-uae-3, for example), and the old names elsewhere.
fs_uae_3_executables = {
    "fs-uae": ["fs-uae-3", "fs-uae"],
    "fs-uae-device-helper": ["fs-uae-device-helper-3", "fs-uae-device-helper"],
}

# FS-UAE 3's app bundle on macOS, in the order looked for: FS-UAE 3.app
# since 3.3.0 (FS-UAE 5's is FS-UAE.app), and FS-UAE.app before that.
FS_UAE_3_APP_NAMES = ["FS-UAE 3", "FS-UAE"]

# FS-UAE 3's project folders next to the launcher's in development mode,
# where its build leaves the programs: fs-uae-3, and fs-uae checked out on
# the fs-uae-3 branch (FS-UAE 3's home until 3.2.35).
FS_UAE_3_PROJECT_DIRS = ["fs-uae-3", "fs-uae"]

# On Windows, FS-UAE 3 and FS-UAE 5 are in Libs/<this triplet>, next to the
# launcher's Libs/x86_64-pc-windows-msvc (see build/__main__.py).
FS_UAE_WINDOWS_TRIPLET = "x86_64-w64-mingw32"

# The name find_executable takes for FS-UAE 5, which the launcher can start
# instead of FS-UAE 3 ("fs-uae"). Its program is FS-UAE in the downloads,
# fs-uae-5 in a system package, and fs-uae in its source tree. FS-UAE and
# fs-uae differ only in case: see check_executable_case.
FS_UAE_5 = "fs-uae-5"


class PluginExecutableFinder:
    def find_executable(self, name: str):
        print("Find executable:", name)
        exe_file = find_executable(name)
        if exe_file:
            exe_file = path.normpath(exe_file)
            print("->", exe_file)
            return exe_file
        print("-> None")
        return None


def find_executable(name: str):
    if name == FS_UAE_5:
        return find_fs_uae_5()
    if fsboot.development():
        exe_file = find_executable_in_development_project_dir(name)
        if exe_file:
            return exe_file
    exe_file = find_executable_in_own_installation(name)
    if exe_file:
        return exe_file
    exe_file = find_executable_in_plugins_dir(name)
    if exe_file:
        return exe_file
    exe_file = find_executable_in_side_by_side_plugin(name)
    if exe_file:
        return exe_file
    return None


def find_fs_uae_5():
    """Finds FS-UAE 5 where FS-UAE 3 is looked for: in development mode in
    the sibling project folder (../fs-uae/od-fs, where its build leaves it),
    then in the launcher's own installation: on macOS in FS-UAE.app next to
    the launcher's app, on Windows in Libs/x86_64-w64-mingw32, and elsewhere
    as fs-uae-5 in the launcher's own folder (/usr/bin in a system install),
    or as FS-UAE at the top of the folder the downloads are unpacked into
    (the launcher is in Libs/<triplet> there)."""
    print("- Find FS-UAE 5")
    exe_dir = fsboot.executable_dir()
    candidates = []
    if fsboot.development():
        project_dir = path.join(exe_dir, "..", "fs-uae", "od-fs")
        candidates += [(project_dir, "fs-uae"), (project_dir, "FS-UAE")]
    if System.macos and fsboot.is_frozen():
        app = path.join(fsboot.app_dir(), "FS-UAE.app")
        candidates.append((path.join(app, "Contents", "MacOS"), "FS-UAE"))
    elif System.windows:
        candidates.append((path.join(exe_dir, "..", FS_UAE_WINDOWS_TRIPLET), "FS-UAE"))
    else:
        candidates.append((exe_dir, "fs-uae-5"))
        if path.basename(path.dirname(exe_dir)) == "Libs":
            candidates.append((path.join(exe_dir, "..", ".."), "FS-UAE"))
    for bin_dir, exe_name in candidates:
        exe_file = path.join(bin_dir, get_exe_name(exe_name))
        if check_executable_case(exe_file):
            return exe_file
    return None


def find_executable_in_development_project_dir(name: str):
    """Finds the executable in a sibling project folder, for the launcher
    run from its git checkout: FS-UAE 3's programs in ../fs-uae-3 (as its
    build leaves them there), a plugin's in ../<plugin name>; first in the
    -private folders when the launcher's own folder ends with -private."""
    print("- Find executable in development project dir")
    if name in fs_uae_3_executables:
        project_dir_names = FS_UAE_3_PROJECT_DIRS
        names = fs_uae_3_executables[name]
    else:
        plugin_name = known_executables.get(name)
        if plugin_name is None:
            return None
        project_dir_names = [plugin_name.lower()]
        names = [name]
    exe_dir = fsboot.executable_dir()
    if exe_dir.endswith("-private"):
        project_dir_names = [f"{x}-private" for x in project_dir_names] + project_dir_names
    for project_dir_name in project_dir_names:
        for exe_name in names:
            exe_file = path.join(exe_dir, "..", project_dir_name, get_exe_name(exe_name))
            if check_executable(exe_file):
                return exe_file
    return None


def find_executable_in_plugins_dir(name: str):
    print("- Find executable in plugins dir")
    plugin_name = known_executables.get(name)
    if plugin_name is None:
        return None
    base_dir = fsboot.base_dir()
    plugins_dir = path.join(base_dir, "System")
    exe_file = find_executable_in_dir_containing_plugin(name, plugins_dir, plugin_name)
    if exe_file:
        return exe_file
    print("  Looking in legacy plugin directories")
    plugins_dir = path.join(base_dir, "Plugins")
    exe_file = find_executable_in_dir_containing_plugin(name, plugins_dir, plugin_name)
    if exe_file:
        return exe_file
    plugins_dir = path.join(base_dir, "Data", "Plugins")
    exe_file = find_executable_in_dir_containing_plugin(name, plugins_dir, plugin_name)
    if exe_file:
        return exe_file
    return None


def find_executable_in_own_installation(name: str):
    """Finds the executable in the launcher's own installation: on macOS in
    the app bundle next to the launcher's (FS-UAE 3.app, else FS-UAE.app),
    on Windows in Libs/x86_64-w64-mingw32 next to the launcher's Libs
    folder, and elsewhere in the launcher's own folder (Libs/<triplet>, or
    /usr/bin in a system install)."""
    print("- Find executable in own installation")
    names = fs_uae_3_executables.get(name, [name])
    if System.macos and fsboot.is_frozen():
        if name in fs_uae_3_executables:
            app_names = FS_UAE_3_APP_NAMES
        else:
            app_name = known_executables.get(name)
            if app_name is None:
                return None
            app_names = [app_name]
        bin_dirs = [
            path.join(fsboot.app_dir(), f"{app_name}.app", "Contents", "MacOS")
            for app_name in app_names
        ]
    elif System.windows:
        bin_dirs = [path.join(fsboot.executable_dir(), "..", FS_UAE_WINDOWS_TRIPLET)]
    else:
        bin_dirs = [fsboot.executable_dir()]
    for bin_dir in bin_dirs:
        for exe_name in names:
            exe_file = path.join(bin_dir, get_exe_name(exe_name))
            if check_executable_case(exe_file):
                return exe_file
    return None


def find_executable_in_side_by_side_plugin(name: str):
    print("- Find executable in side-by-side plugin")
    plugin_name = known_executables.get(name)
    if plugin_name is None:
        return None
    # plugin_dir = fsboot.plugin_dir()
    # if plugin_dir is None:
    #     print("  Not running in a plugin")
    #     return None
    # plugins_dir = path.join(plugin_dir, "..")
    plugins_dir = path.join(fsboot.app_dir(), "..", "..", "..")
    return find_executable_in_dir_containing_plugin(name, plugins_dir, plugin_name)


def find_executable_in_dir_containing_plugin(name: str, plugins_dir: str, plugin_name: str):
    bin_dir = path.join(plugins_dir, plugin_name, os_name(), arch_name())
    return find_executable_in_dir_or_app(name, bin_dir, plugin_name)


def find_executable_in_dir_or_app(name: str, dir: str, plugin_name: str):
    if System.macos:
        exe_file = path.join(dir, f"{plugin_name}.app", "Contents", "MacOS", name)
        if check_executable(exe_file):
            return exe_file
    else:
        exe_file = path.join(dir, get_exe_name(name))
        if check_executable(exe_file):
            return exe_file
    return None


def get_exe_name(name: str) -> str:
    if System.windows:
        return f"{name}.exe"
    return name


def os_name() -> str:
    if System.windows:
        return "Windows"
    elif System.macos:
        return "macOS"
    elif System.linux:
        return "Linux"
    else:
        return "Other"


def arch_name() -> str:
    if platform.machine().lower() in X86_ANY_MACHINES:
        if platform.architecture()[0] == "64bit":
            return "x86-64"
        else:
            return "x86"
    if platform.machine().lower() in ARM64_MACHINES and platform.architecture()[0] == "64bit":
        return "ARM64"
    return "Unknown"


def check_executable(exe_file: str) -> bool:
    if path.exists(exe_file):
        print(f"  Check executable {exe_file}: YES")
        return True
    else:
        print(f"  Check executable {exe_file}: NO")
        return False


def check_executable_case(exe_file: str) -> bool:
    """Whether the executable exists with its name in exactly this case. On
    Windows and macOS, fs-uae (FS-UAE 3) would otherwise also find FS-UAE
    (FS-UAE 5), and the other way around."""
    if not check_executable(exe_file):
        return False
    if path.basename(exe_file) in os.listdir(path.dirname(exe_file)):
        return True
    print("  - but its name differs in case: another FS-UAE version")
    return False
