import atexit
import builtins
import os
import sys
import traceback
from configparser import ConfigParser, Error, NoSectionError

# noinspection PyUnresolvedReferences
from typing import Dict, Set, Tuple

import fsboot
from fsbc.signal import Signal
from fsbc.util import Version
from launcher.version import VERSION, base_version, is_development_version


def find_settings_path(base_dir: str, legacy_dir: str) -> str:
    """The settings file of the base directory base_dir (the data folder, as
    FS-UAE 5 calls it), found as FS-UAE 5 finds it: Settings.ini at the top
    if it exists, otherwise Settings.ini in legacy_dir (the Data folder,
    where FS-UAE Launcher kept it before 3.3.0) if that exists, otherwise
    Settings.ini at the top, created when it is first saved. Existing files
    are not moved, so the launcher and FS-UAE 5 share one file whichever of
    them made it."""
    top = os.path.join(base_dir, "Settings.ini")
    if os.path.exists(top):
        return top
    legacy = os.path.join(legacy_dir, "Settings.ini")
    if os.path.exists(legacy):
        return legacy
    return top


class Settings(object):
    _instance = None

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = Settings()
        return cls._instance

    def __init__(self, app=None, path: str = None) -> None:
        self.app = app
        self.path = path
        self.values = {}  # type: Dict[str, str]
        # Keys set in this process since the file was last read or saved.
        # builtins.set, since this module's set() function hides it.
        self.changed_keys: Set[str] = builtins.set()
        self._provider = SettingsProvider()
        self._loaded = False
        self._loading = False
        self._atexit_registered = False
        self.verbose = True

    def set_path(self, path):
        self.path = path

    def set_provider(self, provider):
        self._provider = provider

    def get(self, key: str, default="") -> str:
        if not self._loading:
            self.load()
        return self.values.get(key, default)

    def set(self, key: str, value: str) -> None:
        if not self._loading:
            self.load()
        if self[key] == value:
            self.log_key_value(key, value, extra="(unchanged)")
            return
        if not self._loading and not self._atexit_registered:
            if self.verbose:
                print("[SETTINGS] Register atexit save path =", self.path)
            atexit.register(self.save)
            self._atexit_registered = True
        self.log_key_value(key, value)
        self.values[key] = value
        self.changed_keys.add(key)
        Signal("setting").notify(key, value)

    def __getitem__(self, key: str):
        return self.get(key)

    def __setitem__(self, key: str, value: str) -> None:
        self.set(key, value)

    def load(self, force=False):
        # print("[SETTINGS] Load", self)
        if (not self._loaded) or force:
            try:
                self._loading = True
                self._provider.load(self, verbose=self.verbose)
            finally:
                self._loading = False
        self._loaded = True
        # print("[SETTINGS] Loaded, path is", self.path)

    def save(self, extra: Dict[str, str] = None) -> None:
        if self.verbose:
            print("[SETTINGS] Save", self)
        self._provider.save(self, extra)

    def log_key_value(self, key, value, extra=""):
        if "username" in key or "password" in key or "auth" in key or "email" in key:
            value = "*CENSORED*"
        if extra:
            extra = " " + extra
        if self.verbose:
            print("[SETTINGS] Set {} = {}{}".format(key, value, extra))


class SettingsProvider:
    """Provides default load and save behavior for Settings. You can subclass
    this and replace the provider on the Settings instance if you want
    customized loading/saving."""

    def load(self, settings, verbose=True):
        cp = ConfigParser(interpolation=None)
        cp.optionxform = str
        path = settings.path
        if settings.app and not path:
            path = settings.app.get_settings_path()
        if not path:
            if verbose:
                print("[SETTINGS] No settings path specified")
            base_dir = fsboot.base_dir()
            path = find_settings_path(base_dir, os.path.join(base_dir, "Data"))
            if verbose:
                print("[SETTINGS] Using default", path)
        if os.path.exists(path):
            if verbose:
                print("[SETTINGS] Loading from", path)
        else:
            if verbose:
                print("[SETTINGS] File", path, "does not exist")
        # Write current settings path back to Settings instance
        settings.path = path
        try:
            cp.read([path], encoding="UTF-8")
        except Exception as e:
            if verbose:
                print("[SETTINGS] Error loading", repr(e))
            return
        try:
            keys = cp.options("settings")
        except NoSectionError:
            return

        values = {}
        for key in sorted(keys):
            if key.startswith("__"):
                if verbose:
                    print("[SETTINGS] Ignoring", key)
                continue
            value = cp.get("settings", key)
            values[key] = value

        file_keys = builtins.set(values)
        for arg in sys.argv:
            if arg.startswith("--settings:"):
                arg = arg[11:]
                key, value = arg.split("=", 1)
                key = key.replace("-", "_")
                values[key] = value
                file_keys.discard(key)

        for key in sorted(values.keys()):
            value = values[key]
            new_key = self.rewrite_key(key)
            if new_key != key:
                # Saved under the new name only, which wins when both are set.
                settings.changed_keys.add(key)
                if not values.get(new_key):
                    settings.set(new_key, value)
                continue
            settings.set(key, value)
            if key in file_keys:
                settings.changed_keys.discard(key)

        version = cp.get("launcher", "version", fallback="0.0.0")
        try:
            fix_settings(settings, version)
        except Exception:
            print("[SETTINGS] Error fixing settings")
            traceback.print_exc()

    def rewrite_key(self, key):
        # FIXME: Should be moved to subclass
        try:
            return key_replacement_table[key]
        except KeyError:
            return key

    def save(self, settings, extra=None):
        """Merges the keys changed in this process, and the sections in extra
        (written whole), into the file as it is on disk, then replaces the
        file atomically. Other keys and sections are kept in their order."""
        changed = {key for key in settings.changed_keys if not key.startswith("__")}
        if not changed and not extra:
            return
        updates: Dict[Tuple[str, str], str] = {
            ("settings", key): settings.values.get(key, "") for key in changed
        }
        replaced: Set[str] = builtins.set()
        for key, value in (extra or {}).items():
            try:
                section, key = key.split("/")
            except ValueError:
                section = "settings"
            if section != "settings":
                replaced.add(section)
            updates[(section, key)] = value

        cp = ConfigParser(interpolation=None)
        cp.optionxform = str
        try:
            with open(settings.path, encoding="UTF-8") as f:
                cp.read_file(f)
        except FileNotFoundError:
            pass
        except (OSError, UnicodeDecodeError, Error) as e:
            print("[SETTINGS] Not saving, could not read", settings.path, e)
            return
        if not cp.has_section("settings"):
            cp.add_section("settings")
        for section in replaced:
            if cp.has_section(section):
                for key in cp.options(section):
                    cp.remove_option(section, key)
        for (section, key), value in sorted(updates.items()):
            # Empty values are not written; a missing key is empty.
            if value:
                if not cp.has_section(section):
                    cp.add_section(section)
                cp.set(section, key, value)
            elif cp.has_section(section):
                cp.remove_option(section, key)
        if not cp.has_section("launcher"):
            cp.add_section("launcher")
        cp.set("launcher", "version", VERSION)

        if settings.verbose:
            print("[SETTINGS] Saving", settings.path)
        temp_path = "{}.{}.tmp".format(settings.path, os.getpid())
        try:
            os.makedirs(os.path.dirname(settings.path), exist_ok=True)
            with open(temp_path, "w", encoding="UTF-8", newline="\n") as f:
                cp.write(f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_path, settings.path)
        except OSError as e:
            print("[SETTINGS] Could not save", settings.path, e)
            if os.path.exists(temp_path):
                os.remove(temp_path)
            return
        settings.changed_keys.clear()


def get(key: str) -> str:
    return Settings.instance().get(key)


def set(key: str, value: str) -> None:
    Settings.instance().set(key, value)


def load() -> None:
    Settings.instance().load()


def save() -> None:
    Settings.instance().save()


def unload() -> None:
    raise NotImplementedError("settings.unload")


def set_path(path: str) -> None:
    Settings.instance().set_path(path)


# FIXME: FS-UAE Launcher specific
def fix_settings(settings, version_str):
    """Fix settings, based on the version used top save the newly loaded
    settings."""
    if is_development_version(version_str):
        version_str = base_version(version_str)
    old = Version(version_str)
    if old < Version("2.9.10"):
        if settings.get("fullscreen_mode"):
            print("[SETTINGS] Reverting fullscreen_mode to default")
            settings.set("fullscreen_mode", "")


# FIXME: FS-UAE Launcher specific
key_replacement_table = {
    "database_arcade": "arcade_database",
    "database_atari": "atari_database",
    "database_c64": "c64_database",
    "database_cpc": "cpc_database",
    "database_dos": "dos_database",
    "database_gb": "gb_database",
    "database_gba": "gba_database",
    "database_gbc": "gbc_database",
    "database_nes": "nes_database",
    "database_psx": "psx_database",
    "database_snes": "snes_database",
    # Renamed in 3.3.0, as the configuration keys (launcher/launcher_config.py).
    "x_whdload_args": "whdload_args",
    "x_whdload_version": "whdload_version",
}
