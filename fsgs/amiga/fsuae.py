import os
import subprocess
import tempfile
import traceback

from fsbc.application import app
from fsbc.settings import Settings
from fsbc.system import macosx, windows
from fsgs.option import Option
from fsgs.plugins.pluginexecutablefinder import FS_UAE_5, PluginExecutableFinder


class FSUAE(object):
    @classmethod
    def can_choose_version(cls):
        """Whether both FS-UAE 3 and FS-UAE 5 are found."""
        finder = PluginExecutableFinder()
        return bool(finder.find_executable("fs-uae") and finder.find_executable(FS_UAE_5))

    @classmethod
    def find_executable(cls):
        """The FS-UAE to start: FS-UAE 3, unless FS-UAE 5 is chosen in the
        settings and both are found."""
        finder = PluginExecutableFinder()
        fs_uae_3 = finder.find_executable("fs-uae")
        if fs_uae_3 and Settings.instance().get(Option.LAUNCHER_FS_UAE_VERSION) == "5":
            return finder.find_executable(FS_UAE_5) or fs_uae_3
        return fs_uae_3

    @classmethod
    def starts_fs_uae_5(cls):
        """Whether find_executable finds FS-UAE 5, and not FS-UAE 3."""
        exe = cls.find_executable()
        return bool(exe) and exe == PluginExecutableFinder().find_executable(FS_UAE_5)

    @classmethod
    def start_with_config(cls, config, cwd=None):
        print("FSUAE.start_with_config:")
        tf = tempfile.NamedTemporaryFile(suffix=".fs-uae", delete=False)
        config_file = tf.name
        with tf:
            for line in config:
                print(line)
                tf.write(line.encode("UTF-8"))
                tf.write(b"\n")
        args = [config_file]
        if cls.starts_fs_uae_5():
            # Only the session, without FS-UAE 5's workspace.
            args.append("--workspace=0")
        return cls.start_with_args(args, cwd=cwd), config_file

    @classmethod
    def start_with_args(cls, args, cwd=None, **kwargs):
        print("FSUAE.start_with_args:", args)
        exe = cls.find_executable()
        if exe is None:
            raise Exception("Could not find fs-uae executable")
        print("current dir (cwd): ", os.getcwd())
        if cwd is not None:
            print("cwd override:", cwd)
        print("using fs-uae executable:", exe)

        app_bundle = None
        if macosx:
            parts = exe.split("/")
            print("parts", parts)
            if parts[-3:-1] == ["Contents", "MacOS"] and parts[-1] in (
                "fs-uae",
                "fs-uae-3",
                "FS-UAE",
            ):
                app_bundle = "/".join(parts[:-3])
                print("app", app_bundle)

        if app_bundle:
            args = [
                "open",
                "-a",
                app_bundle,
                "-n",
                "--wait-apps",
                "--args",
            ] + args
        else:
            args = [exe] + args

        # if "--always-on-top" in sys.argv:
        #     args += ["--always-on-top"]

        print(args)
        for name in ["SDL_VIDEODRIVER", "__GL_SYNC_TO_VBLANK"]:
            if name in os.environ:
                print("{0} was present in environment, removing!".format(name))
                del os.environ[name]
        env = os.environ.copy()
        print(repr(env))
        # env = None
        try:
            cls.center_window(args, env)
        except Exception:
            traceback.print_exc()
        cls.add_environment_from_settings(env)
        # env[str("SDL_VIDEO_WINDOW_POS")] = "0,0"
        # args += ["--fullscreen-mode", "desktop"]
        if windows:
            p = subprocess.Popen(args, cwd=cwd, env=env, close_fds=True, **kwargs)
        else:
            p = subprocess.Popen(args, cwd=cwd, env=env, **kwargs)
        return p

    @classmethod
    def add_environment_from_settings(cls, env):
        try:
            values = app.settings.values
        except AttributeError:
            values = {}
        for key, value in values.items():
            if not key.isupper():
                continue
            # Check if it looks like a valid environment variable
            for c in key:
                if c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789":
                    break
            else:
                print("[ENV] {} = {}".format(key, value))
                env[key] = value

    @classmethod
    def center_window(cls, args, env):
        # FIXME: does not really belong here (dependency loop)
        from launcher.launcher_config import LauncherConfig
        from launcher.launcher_settings import LauncherSettings

        width = LauncherConfig.get("window_width") or LauncherSettings.get("window_width")
        height = LauncherConfig.get("window_height") or LauncherSettings.get("window_height")
        try:
            width = int(width)
        except Exception:
            width = 960
        try:
            height = int(height)
        except Exception:
            height = 540
        from launcher.ui.launcherwindow import LauncherWindow

        if LauncherWindow.current() is None:
            return

        main_w, main_h = LauncherWindow.current().get_size()
        main_x, main_y = LauncherWindow.current().get_position()

        x = main_x + (main_w - width) // 2
        y = main_y + (main_h - height) // 2

        # FIXME: re-implement without wx
        # if windows:
        #     import wx
        #    y += wx.SystemSettings_GetMetric(wx.SYS_CAPTION_Y)

        env[str("SDL_VIDEO_WINDOW_POS")] = str("{0},{1}".format(x, y))
        args.append("--window-x={0}".format(x))
        args.append("--window-y={0}".format(y))
        # print("window position", env["SDL_VIDEO_WINDOW_POS"])
        # os.environ["SDL_VIDEO_WINDOW_POS"] = "{0},{1}".format(x, y)
