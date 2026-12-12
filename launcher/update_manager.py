import threading
import traceback

import launcher.version
from fsbc.application import Application
from fsbc.system import linux, macosx, windows
from fsbc.util import compare_versions, unused
from fsgs.network import http_get
from fstd.desktop import open_url_in_browser

from .launcher_settings import LauncherSettings
from .launcher_signal import LauncherSignal


class UpdateManager:
    @classmethod
    def run_update_check(cls):
        threading.Thread(target=cls.update_thread_function).start()

    @classmethod
    def update_thread_function(cls):
        try:
            cls._update_thread_function()
        except Exception:
            traceback.print_exc()

    @classmethod
    def series(cls):
        if launcher.version.is_development_version():
            # Development builds from the dist workflow are checked against
            # the releases.
            return "stable"
        if "dev" in Application.instance().version:
            return "devel"
        elif "beta" in Application.instance().version:
            return "beta"
        return "stable"

    @classmethod
    def _update_thread_function(cls):
        if windows:
            platform = "windows"
        elif macosx:
            platform = "macosx"
        elif linux:
            platform = "linux"
        else:
            platform = "other"
        url = "https://fs-uae.net/{0}/latest-{1}".format(
            cls.series(), platform
        )
        r = http_get(url)
        r.raise_for_status()
        version_str = r.text.strip()
        print("latest version available: ", version_str)
        print("current version: ", launcher.version.VERSION)
        if launcher.version.is_development_version():
            # A development build (<version>-dev.<date>T<time>+g<hash>,
            # which compare_versions does not take) is older than the
            # release of its version.
            result = compare_versions(
                version_str, launcher.version.base_version()
            )
            if result == 0:
                result = 1
        else:
            result = compare_versions(version_str, launcher.version.VERSION)
        print("update check result: ", result)
        if result > 0 and version_str != "9.9.9":
            web_url = "https://fs-uae.net/{0}/download/".format(cls.series())
            LauncherSignal.broadcast("update_available", version_str, web_url)
            # FIXME: Thread safety...
            # FIXME: Use above signal instead
            LauncherSettings.set("__update_available", version_str)

    @classmethod
    def start_update(cls, version_str):
        unused(version_str)
        web_url = "https://fs-uae.net/{0}/download/".format(cls.series())
        open_url_in_browser(web_url)
