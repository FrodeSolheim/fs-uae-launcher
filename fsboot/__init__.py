import ctypes
import getpass
import logging
import os
import subprocess
import sys
import time
from functools import lru_cache
from typing import Dict, MutableMapping, Optional, Tuple

from fsboot import directories

# The original argument list at boot time, before any modifications
_argv = []  # type: List[str]

# The current directory when the application was started
_cwd = os.getcwd()

# Key-value store
_values: Dict[str, str] = {}

# Found Plugin/Python code override directory
_plugin_code_override = False

logger = logging.getLogger("BOOT")
perf_counter_epoch = time.perf_counter()


def init() -> None:
    global _argv, _cwd
    _cwd = os.getcwd()
    _argv = sys.argv.copy()

    # The bootloader changes LD_LIBRARY_PATH on Linux and the BSDs.
    if is_frozen() and sys.platform not in ("win32", "darwin"):
        restore_library_path(os.environ)
    setup_python_path()
    print("sys.path =", sys.path)


def restore_library_path(env: MutableMapping[str, str]) -> None:
    """Undoes what PyInstaller's bootloader did to LD_LIBRARY_PATH (Linux),
    so that the programs the launcher starts (FS-UAE, the other emulators,
    xdg-open, ...) inherit the user's environment. The bootloader puts its
    own library folder first, saving the old value, if any, in
    LD_LIBRARY_PATH_ORIG; LD_LIBRARY_PATH is searched before a program's
    rpath, so FS-UAE would otherwise use the launcher's copies of libraries
    with the same names. The launcher itself is not affected: the dynamic
    loader reads LD_LIBRARY_PATH only when the process starts."""
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env.pop("LD_LIBRARY_PATH_ORIG")
    else:
        env.pop("LD_LIBRARY_PATH", None)


def set(key: str, value: str) -> None:
    _values[key] = value


def get(key: str, default: str = "") -> str:
    return _values.get(key, default)


def setup_logging() -> None:
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG)
    # formatter = logging.Formatter(
    #     "[%(name)s] - %(asctime)s - %(levelname)s - %(message)s")
    formatter = logging.Formatter("[%(name)s] %(message)s")
    ch.setFormatter(formatter)
    root.addHandler(ch)


if "--workspace" in sys.argv:
    # Hack
    set("fws", "1")
if "--openretro" in sys.argv:
    # Hack
    set("openretro", "1")
if "--logging" in sys.argv:
    setup_logging()
    sys.argv.remove("--logging")


@lru_cache()
def executable_dir() -> str:
    """Returns the directory containing the executable (or main script)."""
    logger.debug("executable_dir")
    logger.debug("sys.executable = %s", sys.executable)
    if "python" in os.path.basename(sys.executable):
        logger.debug("Using sys.argv[0] instead of python interpreter path")
        # We do not want the directory of the (installed) python
        # interpreter, but rather the main application script.
        logger.debug("sys.argv[0] = %s", repr(sys.argv[0]))
        path = os.path.dirname(os.path.abspath(sys.argv[0]))
        logger.debug("%s", repr(path))
    else:
        path = os.path.dirname(sys.executable)
    if not os.path.isabs(path):
        logger.warning(
            "WARNING: executable_dir %s is not absolute", repr(path)
        )
        print(
            f"WARNING: executable_dir {repr(path)} is not absolute",
            file=sys.stderr,
        )
    logger.debug("executable_dir = %s", repr(path))
    return path


@lru_cache()
def app_dir() -> str:
    """Returns the (absolute) directory containing the application.

    This is the same as the executable_dir, except for macOS where the
    directory containing the .app bundle is returned.
    """
    app_dir = executable_dir()
    if is_macos() and is_frozen():
        # Break out of .app/Contents/MacOS
        app_dir = os.path.normpath(os.path.join(app_dir, "..", "..", ".."))
    return app_dir


@lru_cache()
def plugin_dir() -> Optional[str]:
    """Returns the (absolute) directory containing the plugin (or None)."""
    plugin_dir = os.path.join(app_dir(), "..", "..")
    if os.path.exists(os.path.join(plugin_dir, "Plugin.ini")):
        return plugin_dir
    return None


if sys.platform == "win32":
    S_OK = 0
    CSIDL_DESKTOP = 0
    CSIDL_PERSONAL = 5
    CSIDL_APPDATA = 26
    CSIDL_MYPICTURES = 39
    CSIDL_PROFILE = 40
    CSIDL_COMMON_DOCUMENTS = 46
    from ctypes import windll, wintypes

    _SHGetFolderPath = windll.shell32.SHGetFolderPathW
    _SHGetFolderPath.argtypes = [
        wintypes.HWND,
        ctypes.c_int,
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPCWSTR,
    ]

    def csidl_dir(csidl):
        path_buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        result = _SHGetFolderPath(0, csidl, 0, 0, path_buf)
        if result != S_OK:
            raise RuntimeError(
                "Could not find common directory for CSIDL {}".format(csidl)
            )
        return path_buf.value

    class WinPathsException(Exception):
        pass

    def err_unless_zero(result):
        if result == 0:
            return result
        else:
            raise WinPathsException(
                "Failed to retrieve windows path: %s" % result
            )

    _SHGetFolderPath.restype = err_unless_zero


@lru_cache()
def user_name() -> str:
    name = getpass.getuser()
    return name


@lru_cache()
def xdg_user_dir(name: str) -> Optional[str]:
    try:
        process = subprocess.Popen(
            ["xdg-user-dir", name], stdout=subprocess.PIPE
        )
        assert process.stdout is not None
        pathBytes = process.stdout.read().strip()
        path = pathBytes.decode("UTF-8")
        logger.debug("XDG user dir %s => %s", name, repr(path))
    except Exception:
        return None
    else:
        return path


@lru_cache()
def home_dir() -> str:
    if sys.platform == "win32":
        path = csidl_dir(CSIDL_PROFILE)
    else:
        path = os.path.expanduser("~")
    assert isinstance(path, str)
    # path = unicode_path(path)
    return path


@lru_cache()
def documents_dir(create: bool = False) -> str:
    if sys.platform == "win32":
        path = csidl_dir(CSIDL_PERSONAL)
    elif sys.platform == "darwin":
        path = os.path.join(home_dir(), "Documents")
    else:
        path = xdg_user_dir("DOCUMENTS")
        if not path:
            path = home_dir()
    assert isinstance(path, str)
    # path = unicode_path(path)
    if create and not os.path.isdir(path):
        os.makedirs(path)
    return path


@lru_cache()
def portable_dir() -> Optional[str]:
    path = executable_dir()
    last = ""
    while not last == path:
        portable_ini_path = os.path.join(path, "Portable.ini")
        logger.debug("Checking %s", repr(portable_ini_path))
        if os.path.exists(portable_ini_path):
            logger.debug("Detected portable dir: %s", repr(path))
            return path
        last = path
        path = os.path.dirname(path)
    logger.debug("No Portable.ini found in search path")
    return None


@lru_cache()
def common_data_dir(create: bool = False) -> str:
    if sys.platform == "win32":
        path = csidl_dir(CSIDL_APPDATA)
    elif sys.platform == "darwin":
        path = os.path.join(home_dir(), "Library", "Application Support")
    else:
        path = os.path.join(home_dir(), ".local", "share")
        path = os.environ.get("XDG_DATA_HOME", path)
    # path = unicode_path(path)
    if create and not os.path.exists(path):
        os.makedirs(path)
    return path


@lru_cache()
def app_data_dir(app: str) -> str:
    return os.path.join(common_data_dir(), app)


@lru_cache()
def app_config_dir(app: str) -> str:
    # if not app:
    #     app = get_app_id()
    if sys.platform == "win32":
        path = app_data_dir(app)
    elif sys.platform == "darwin":
        path = os.path.join(home_dir(), "Library", "Preferences", app)
    else:
        path = os.path.join(home_dir(), ".config")
        path = os.environ.get("XDG_CONFIG_HOME", path)
        path = os.path.join(path, app)
        # path = unicode_path(path)
    if not os.path.isdir(path):
        os.makedirs(path)
    return path


@lru_cache()
def custom_path(name: str) -> Optional[str]:
    if get("openretro") == "1":
        app_names = ["openretro"]
    else:
        app_names = ["fs-uae-launcher", "fs-uae"]
    for app_name in app_names:
        key_path = os.path.join(app_config_dir(app_name), name)
        logger.debug("Checking %s", repr(key_path))
        if os.path.exists(key_path):
            try:
                with open(key_path, "r", encoding="UTF-8") as f:
                    path = f.read().strip()
                    break
            except Exception as e:
                logger.debug("Error reading custom path %s", repr(e))
    else:
        return None
    path_lower = path.lower()
    if path_lower.startswith("$home/") or path_lower.startswith("$home\\"):
        path = os.path.join(home_dir(), path[6:])
    elif path_lower.startswith("~/") or path_lower.startswith("~\\"):
        path = os.path.join(home_dir(), path[2:])
    print(f"custom_path {name!r} -> {path!r}")
    logger.debug("custom_path %r -> %r", name, path)
    return path


def own_base_dir_lookup() -> bool:
    """OpenRetro mode and base_dir_name keep their own base directory lookup,
    without Paths.ini."""
    return get("openretro") == "1" or bool(get("base_dir_name"))


@lru_cache()
def base_dir_option() -> Optional[str]:
    """The --base-dir= option, which is removed from sys.argv."""
    for arg in sys.argv[1:]:
        if arg.startswith("--base-dir="):
            sys.argv.remove(arg)
            return arg[11:]
    return None


def _getBaseDirectoryBeforeNormalization() -> Tuple[str, bool]:
    """The base directory in OpenRetro mode or with base_dir_name, and
    whether it is the portable directory."""
    path: Optional[str]
    logger.debug("Find base_dir")
    path = base_dir_option()
    if path:
        path = os.path.abspath(path)
        logger.debug("Using base_dir via argv: %r", path)
        return path, False

    path = portable_dir()
    if path:
        return path, True

    if get("openretro") == "1":
        logger.debug("Checking OPENRETRO_BASE_DIR")
        path = os.environ.get("OPENRETRO_BASE_DIR", "")
        if path:
            logger.debug("Using base_dir via OPENRETRO_BASE_DIR: %r", path)
            return path, False

    else:
        logger.debug("Checking FS_UAE_BASE_DIR")
        path = os.environ.get("FS_UAE_BASE_DIR", "")
        if path:
            logger.debug("Using base_dir via FS_UAE_BASE_DIR: %r", path)
            return path, False

    path = custom_path("base-dir")
    if path:
        logger.debug("Using base_dir via custom path config: %r", path)
        return path, False

    if get("base_dir_name"):
        path = os.path.join(home_dir(), get("base_dir_name"))
    else:
        path = os.path.join(home_dir(), "OpenRetro")
    logger.debug("Using default base_dir %r", path)
    return path, False


# The directories of the own lookup: where FS-UAE Launcher kept them in its
# base directory before Paths.ini.
_OWN_LOOKUP_DIRS = {
    "roms_dir": "Kickstarts",
    "hard_drives_dir": "Hard Drives",
    "save_states_dir": "Save States",
    "keyboards_dir": os.path.join("Data", "Devs", "Keyboards"),
    "shaders_dir": os.path.join("Data", "Shaders"),
    "plugins_dir": "System",
    "floppy_sounds_dir": "Floppy Sounds",
    "whdload_dir": "",
    "saves_dir": os.path.join("Data", "Saves"),
    "images_dir": os.path.join("Data", "Images"),
    "databases_dir": os.path.join("Data", "Databases"),
}


def _own_lookup_result() -> directories.Result:
    path, portable = _getBaseDirectoryBeforeNormalization()
    path = os.path.normpath(path)
    return directories.Result(
        lookup=(
            directories.Lookup.PORTABLE
            if portable
            else directories.Lookup.CHOSEN
        ),
        paths_ini_status=directories.PathsIniStatus.DETECTED,
        paths_ini=os.path.join(path, "Paths.ini"),
        base_dir=path,
        directories={
            key: os.path.normpath(
                os.path.join(
                    path,
                    _OWN_LOOKUP_DIRS.get(key, directories.FOLDER_NAMES[key]),
                )
            )
            for key in directories.KNOWN_DIRS
        },
        settings_file=os.path.join(path, "Data", "Settings.ini"),
    )


class DirectoryError(OSError):
    """A directory could not be resolved or created. The message names the
    directory and Paths.ini, for the user."""


def _absolute(path: Optional[str]) -> Optional[str]:
    """A chosen base directory relative to the working directory made
    absolute, as FS-UAE Launcher always took --base-dir=."""
    return os.path.abspath(path) if path else path


@lru_cache()
def resolve_directories() -> directories.Result:
    """The base directory, the known directories and the settings file,
    resolved once. Paths.ini is read, or written by directory detection,
    except in OpenRetro mode or with base_dir_name."""
    if own_base_dir_lookup():
        return _own_lookup_result()
    return directories.resolve(
        directories.Input(
            exe_dir=executable_dir(),
            env_base_dir=_absolute(os.environ.get("FS_UAE_BASE_DIR")),
            base_dir_option=_absolute(base_dir_option()),
            timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
        )
    )


def _resolved() -> directories.Result:
    result = resolve_directories()
    if result.error is not None:
        raise DirectoryError(directory_error_message(result.error, result))
    return result


def directory_error_message(
    error: directories.Error, result: directories.Result
) -> str:
    """The error for the user. One about a directory also says where its
    location comes from."""
    if error.code != directories.ErrorCode.CREATE_DIR:
        return str(error)
    if result.paths_ini_status == directories.PathsIniStatus.DETECTED:
        source = (
            f"There is no {result.paths_ini}; the directory was found by "
            f"directory detection in {result.base_dir}."
        )
    else:
        source = f"Its location is set in {result.paths_ini}."
    return f"{error}\n\n{source}"


def init_directories() -> Optional[str]:
    """Resolves the directories and creates the startup directories.
    Returns the error for the user, or None."""
    result = resolve_directories()
    if result.error is not None:
        return directory_error_message(result.error, result)
    print(
        f"[DIRECTORIES] Lookup: {result.lookup}, Paths.ini "
        f"{result.paths_ini_status}: {result.paths_ini}"
    )
    if own_base_dir_lookup():
        error = None
    else:
        error = directories.create_startup_dirs(result)
    if error is None:
        try:
            os.makedirs(result.base_dir, exist_ok=True)
        except OSError as e:
            error = directories.Error(
                directories.ErrorCode.CREATE_DIR,
                f"could not create {result.base_dir}: {e.strerror}",
                result.base_dir,
            )
    if error is not None:
        return directory_error_message(error, result)
    return None


def lookup() -> directories.Lookup:
    """Which step of the lookup order gave the folder Paths.ini is in."""
    return _resolved().lookup


def is_portable() -> bool:
    return lookup() == directories.Lookup.PORTABLE


def data_dir() -> str:
    """The folder Paths.ini is in: the data directory, the portable
    directory or the chosen base directory."""
    return os.path.dirname(_resolved().paths_ini)


def paths_ini() -> str:
    return _resolved().paths_ini


def fs_uae_3_base_dir() -> Optional[str]:
    """The base directory FS-UAE 3 and its device helper are given, so that
    they make FS-UAE Launcher's lookup: the folder Paths.ini is in with a
    chosen base directory or in portable mode, None otherwise (they then
    find the same data directory themselves)."""
    if lookup() in (directories.Lookup.CHOSEN, directories.Lookup.PORTABLE):
        return os.path.abspath(data_dir())
    return None


def known_dir(key: str) -> str:
    """A known directory (by its Paths.ini key), which may not exist."""
    return _resolved().directories[key]


def create_known_dir(key: str) -> str:
    """A known directory, created with its parents when missing."""
    result = _resolved()
    error = directories.create_dir(result, key)
    if error is not None:
        raise DirectoryError(directory_error_message(error, result))
    return result.directories[key]


def settings_file() -> str:
    return _resolved().settings_file


@lru_cache()
def base_dir() -> str:
    return _resolved().base_dir


def getBaseDirectory() -> str:
    return base_dir()


@lru_cache()
def development() -> bool:
    # FIXME: Document option
    if "--development-mode=0" in sys.argv:
        return False
    result = os.path.exists(os.path.join(executable_dir(), "pyproject.toml"))
    logger.info("Development mode: %s", result)
    return result


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def is_macos() -> bool:
    return sys.platform == "darwin"


def setup_frozen_python_libs() -> None:
    return

    # libs_dir = os.path.abspath(
    #     os.path.join(executable_dir(), "..", "..", "Python")

    # libs_dirs = [executable_dir()]
    # if sys.platform == "darwin":
    #     # Add .app/Contents/Python to libs_dirs
    #     libs_dir = os.path.abspath(
    #         os.path.join(executable_dir(), "..", "Python")
    #     )
    #     print(libs_dir, os.path.exists(libs_dir))
    #     if os.path.exists(libs_dir):
    #         libs_dirs.append(libs_dir)
    # libs_dir = os.path.abspath(
    #     os.path.join(executable_dir(), "..", "..", "Python")
    # )
    # print(libs_dir, os.path.exists(libs_dir))
    # if os.path.exists(libs_dir):
    #     libs_dirs.append(libs_dir)
    # else:
    #     libs_dir = os.path.abspath(
    #         os.path.join(
    #             executable_dir(), "..", "..", "..", "..", "..", "Python"
    #         )
    #     )
    #     print(libs_dir, os.path.exists(libs_dir))
    #     if os.path.exists(libs_dir):
    #         libs_dirs.append(libs_dir)
    # for libs_dir in libs_dirs:
    #     for item in os.listdir(libs_dir):
    #         if item.endswith(".zip"):
    #             path = os.path.join(libs_dir, item)
    #             print("adding", path)
    #             sys.path.insert(0, path)


def plugin_code_override() -> bool:
    return _plugin_code_override


# from importlib.abc import MetaPathFinder

# _python_dir: str


# class OverrideImporter(MetaPathFinder):

#     # def find_spec(self, fullname, path, target=None):
#     #     from importlib.util import spec_from_loader
#     #     loader = self.find_module(fullname, path)
#     #     if loader is None:
#     #         return None
#     #     spec = spec_from_loader(fullname, loader)
#     #     print(spec)
#     #     return spec

#     # FIXME: Any
#     def find_module(self, fullname: str, path: str) -> Any:
#         from importlib.machinery import SourceFileLoader

#         print("CustomImporter.find_module", fullname, path)
#         # if path is None:
#         #     raise Exception("")
#         if path is None:
#             package_path = os.path.join(_python_dir, fullname, "__init__.py")
#             print(package_path)
#             if os.path.exists(package_path):
#                 print("->", package_path)
#                 return SourceFileLoader(fullname, package_path)
#             # module_path = os.path.join(_python_dir, f"{fullname}.py")
#             # if os.path.exists(module_path):
#             #     return SourceFileLoader(fullname, module_path)
#         else:
#             if len(path) == 0:
#                 return None
#             name = fullname.rsplit(".", 1)[-1]
#             package_path = os.path.join(path[0], name, "__init__.py")
#             print(package_path)
#             if os.path.exists(package_path):
#                 print("->", package_path)
#                 return SourceFileLoader(fullname, package_path)
#             module_path = os.path.join(path[0], f"{name}.py")
#             print(module_path)
#             if os.path.exists(module_path):
#                 print("->", module_path)
#                 return SourceFileLoader(fullname, module_path)
#         print("->", None)
#         return None


def setup_python_path_frozen() -> None:
    """Allow overriding code from Plugin/Python directory."""
    print("setup_python_path_frozen")
    # global _python_dir
    # base_dir = plugin_dir() or app_dir()
    # python_dir = os.path.join(base_dir, "Python")
    # # print("Check", python_dir)
    # # if os.path.exists(python_dir):
    # #     # sys.path.insert(0, python_dir)
    # #     # _plugin_code_override = True
    # #     _python_dir = python_dir
    # #     sys.meta_path.insert(0, OverrideImporter())
    # #     print("sys.meta_path", sys.meta_path)


def setup_python_path() -> None:
    # print("setup_python_path")
    if is_frozen():
        setup_python_path_frozen()
