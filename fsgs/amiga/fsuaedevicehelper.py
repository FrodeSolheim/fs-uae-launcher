import os
import subprocess

from fsbc import settings
from fsgs.option import Option
from fsgs.plugins.pluginexecutablefinder import PluginExecutableFinder

from .fsuae import FSUAE


class FSUAEDeviceHelper(object):
    @classmethod
    def start_with_args(cls, args, **kwargs):
        print("FSUAE.start_with_args:", args)
        exe = PluginExecutableFinder().find_executable("fs-uae-device-helper")
        if exe is None:
            raise Exception("Could not find fs-uae-device-helper executable")
        print("current dir (cwd): ", os.getcwd())
        print("using fs-uae executable:", exe)
        args = [exe] + args
        print(args)
        env = os.environ.copy()
        if settings.get(Option.FAKE_JOYSTICKS):
            try:
                fake_joysticks = int(settings.get(Option.FAKE_JOYSTICKS))
            except ValueError:
                print(
                    "WARNING: fake_joysticks contains invalid value",
                    repr(settings.get(Option.FAKE_JOYSTICKS)),
                )
            else:
                env["FSGS_FAKE_JOYSTICKS"] = str(fake_joysticks)
        FSUAE.add_environment_from_settings(env)
        FSUAE.set_base_dir_variable(env)
        process = subprocess.Popen(
            args,
            env=env,
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
            **kwargs,
        )
        return process

    @classmethod
    def report_failure(cls, args, returncode, errors):
        """Logs that the helper exited with an error (its stderr, as
        bytes, says which)."""
        print(
            f"[INPUT] WARNING: fs-uae-device-helper {' '.join(args)} failed "
            f"(exit code {returncode}):",
            errors.decode("UTF-8", "replace").strip(),
        )
