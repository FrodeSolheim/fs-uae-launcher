import logging
import os
import warnings
from functools import lru_cache


import fsboot
from fsboot.screenshotdir import get_default_screenshots_dir
from fsbc.paths import Paths
from fsbc.settings import Settings
from fsbc.system import windows
from fsbc.user import get_common_documents_dir
from fsgs import openretro


def _real_case(path, create=False):
    """The path in the file system's case, when it exists; with create,
    created first (with its parents) when missing."""
    if create:
        os.makedirs(path, exist_ok=True)
    if os.path.exists(path):
        return Paths.get_real_case(path)
    return path


class FSGSDirectories(object):
    @classmethod
    def initialize(cls):
        warnings.warn(DeprecationWarning)
        logging.debug("[DEPRECATED] FSGSDirectories.initialize")
        cls._initialize()

    @classmethod
    def _initialize(cls):
        if hasattr(cls, "_initialized") and cls._initialized:
            return
        logging.debug("FSGSDirectories._initialize")
        cls.get_base_dir()
        cls._initialized = True

    @classmethod
    @lru_cache()
    def get_base_dir(cls) -> str:
        path = fsboot.base_dir()
        # Configuration and file database depends on path normalization,
        # especially for cross-platform portable mode.
        path = Paths.get_real_case(path)
        return path

    @classmethod
    @lru_cache()
    def _known_dir(cls, key, create=True):
        """A known directory from Paths.ini (by its key), created when
        missing unless create is False."""
        if create:
            path = fsboot.create_known_dir(key)
        else:
            path = fsboot.known_dir(key)
        return _real_case(path)

    @classmethod
    @lru_cache()
    def _own_dir(cls, name, create=True):
        """One of FS-UAE Launcher's own folders, under the base directory."""
        return _real_case(os.path.join(cls.get_base_dir(), name), create)

    @classmethod
    @lru_cache()
    def _openretro_dir(cls, path):
        return _real_case(path, create=True)

    @classmethod
    def get_configurations_dir(cls):
        if openretro:
            return cls._openretro_dir(
                os.path.join(cls.get_data_dir(), "Configs")
            )
        return cls._known_dir("configurations_dir")

    @classmethod
    def get_controllers_dir(cls):
        if openretro:
            return cls._openretro_dir(
                os.path.join(cls.get_data_dir(), "Devs", "Joysticks")
            )
        return cls._known_dir("controllers_dir")

    @classmethod
    def get_keyboards_dir(cls):
        return cls._known_dir("keyboards_dir", create=False)

    @classmethod
    def get_kickstarts_dir(cls):
        if openretro:
            return cls._openretro_dir(os.path.join(cls.media_dir(), "ROMs"))
        return cls._known_dir("roms_dir")

    @classmethod
    def downloads_dir(cls):
        return cls._own_dir("Downloads")

    @classmethod
    def ensure_downloads_dir(cls):
        path = cls.downloads_dir()
        if not os.path.exists(path):
            os.makedirs(path)
        return path

    @classmethod
    def get_floppies_dir(cls):
        if openretro:
            return cls._openretro_dir(
                os.path.join(cls.media_dir(), "Floppies")
            )
        return cls._known_dir("floppies_dir")

    @classmethod
    def get_hard_drives_dir(cls):
        if openretro:
            return cls._openretro_dir(
                os.path.join(cls.media_dir(), "HardDrives")
            )
        return cls._known_dir("hard_drives_dir")

    @classmethod
    def get_cdroms_dir(cls):
        if openretro:
            return cls._openretro_dir(os.path.join(cls.media_dir(), "CD-ROMs"))
        return cls._known_dir("cdroms_dir")

    @classmethod
    @lru_cache()
    def get_logs_dir(cls):
        return cls._known_dir("logs_dir")

    @classmethod
    def get_data_dir(cls):
        """The base directory's Data folder: OpenRetro's folders, and files
        of other emulators. Not created here."""
        return cls._own_dir("Data", create=False)

    @classmethod
    def databases_dir(cls):
        return cls._known_dir("databases_dir")

    @classmethod
    def images_dir(cls):
        return cls._known_dir("images_dir")

    @classmethod
    def media_dir(cls):
        return cls._own_dir("Media")

    @classmethod
    @lru_cache()
    def images_dir_for_sha1(cls, sha1):
        path = os.path.join(cls.images_dir(), sha1[:2])
        return path

    @classmethod
    def get_launcher_dir(cls):
        return cls.get_data_dir()

    @classmethod
    def get_titles_dir(cls):
        if openretro:
            return os.path.join(cls.get_data_dir(), "Titles")
        return cls._own_dir("Titles", create=False)

    @classmethod
    def saves_dir(cls):
        return cls._known_dir("saves_dir")

    @classmethod
    def get_save_states_dir(cls):
        if openretro:
            return cls._openretro_dir(
                os.path.join(cls.get_data_dir(), "Saves")
            )
        return cls._known_dir("save_states_dir")

    @classmethod
    @lru_cache()
    def _screenshots_output_dir(cls):
        path = Settings.instance()["screenshots_output_dir"]
        if not path:
            path = get_default_screenshots_dir()
            if path is None:
                # REVIEW: no home directory either; the launch fails.
                raise OSError("No home directory for screenshots")
        return path

    @classmethod
    def screenshots_output_dir(cls, create=True):
        """Where taken screenshots go: the setting, or the default
        screenshots directory. Created unless create is False."""
        path = cls._screenshots_output_dir()
        if create and not os.path.exists(path):
            os.makedirs(path)
        return path

    @classmethod
    def get_screenshots_dir(cls):
        if openretro:
            return os.path.join(cls.get_data_dir(), "Screenshots")
        return cls._own_dir("Screenshots", create=False)

    @classmethod
    @lru_cache()
    def get_images_dir(cls):
        cls._initialize()
        path = cls.get_base_dir()
        return path

    @classmethod
    def get_covers_dir(cls):
        if openretro:
            return os.path.join(cls.get_data_dir(), "Covers")
        return cls._own_dir("Covers", create=False)

    @classmethod
    def get_themes_dir(cls):
        if openretro:
            return cls._openretro_dir(
                os.path.join(cls.get_data_dir(), "Themes")
            )
        return cls._known_dir("themes_dir")

    @classmethod
    def get_plugins_dir(cls):
        return cls._known_dir("plugins_dir")

    @classmethod
    @lru_cache()
    def get_plugins_dirs(cls):
        """Where plugins are looked for: plugins_dir, then the legacy
        System, Plugins and Data/Plugins in the base directory."""
        paths = [cls.get_plugins_dir()]
        for name in ("System", "Plugins", os.path.join("Data", "Plugins")):
            path = os.path.join(cls.get_base_dir(), name)
            if path not in paths:
                paths.append(path)
        return paths

    @classmethod
    def get_whdload_dir(cls):
        """Where WHDLoad.key and WHDLoad.prefs are."""
        return cls._known_dir("whdload_dir", create=False)

    @classmethod
    @lru_cache()
    def get_cache_dir(cls):
        path = cls._known_dir("cache_dir")
        if not os.path.exists(os.path.join(path, ".nobackup")):
            open(os.path.join(path, ".nobackup"), "w").close()
        return path

    @classmethod
    @lru_cache()
    def get_files_dirs(cls):
        paths = [cls.get_floppies_dir(), cls.get_cdroms_dir()]
        return paths

    @classmethod
    @lru_cache()
    def get_titles_dirs(cls):
        paths = [cls.get_titles_dir()]
        return paths

    @classmethod
    @lru_cache()
    def get_screenshots_dirs(cls):
        paths = [cls.get_screenshots_dir()]
        return paths

    @classmethod
    @lru_cache()
    def get_images_dirs(cls):
        paths = [cls.get_images_dir()]
        return paths

    @classmethod
    @lru_cache()
    def get_covers_dirs(cls):
        paths = [cls.get_covers_dir()]
        return paths

    @classmethod
    @lru_cache()
    def get_themes_dirs(cls):
        paths = [cls.get_themes_dir()]
        return paths

    @classmethod
    def get_amiga_forever_directories(cls):
        paths = []
        if fsboot.is_portable():
            # Portable version, don't try to find ROM files outside the
            # portable directory by default.
            pass
        else:
            if windows:
                path = get_common_documents_dir()
                path = os.path.join(path, "Amiga Files")
                if os.path.exists(path):
                    paths.append(path)
            else:
                path = os.path.expanduser(
                    "~/.wine/drive_c/users/Public/Documents/Amiga Files"
                )
                if os.path.exists(path):
                    paths.append(path)
        path = cls.get_base_dir()
        path = os.path.join(path, "AmigaForever", "Amiga Files")
        if os.path.exists(path):
            paths.append(path)
        return paths

    @classmethod
    def get_default_search_path(cls):
        paths = []
        path = cls.get_base_dir()
        paths.append(path)
        for path in cls.get_amiga_forever_directories():
            paths.append(path)
        return paths
