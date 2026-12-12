import os
import platform
import re
import sys
from functools import lru_cache
from typing import Optional

import requests

from fsbc.application import app
from fsbc.settings import Settings
from fsgs.FSGSDirectories import FSGSDirectories


@lru_cache()
def default_openretro_server_from_file():
    server = None
    p = os.path.join(
        FSGSDirectories.get_data_dir(), "Settings", "database-server"
    )
    if os.path.exists(p):
        with open(p, "r", encoding="UTF-8") as f:
            server = f.read().strip()
    return server


def default_openretro_server():
    return "https://openretro.org"


def fs_uae_url_from_sha1_and_name(sha1, name):
    return "https://fs-uae.net/s/sha1/{0}/{1}".format(sha1, name)


def openretro_server():
    server = Settings.instance()["database_server"]
    if not server:
        server = default_openretro_server_from_file()
    if not server:
        server = default_openretro_server()
    if "://" in server:
        scheme, host = server.split("://")
    else:
        scheme = "http"
        host = server
    return scheme, host


def openretro_scheme():
    # if openretro_host() == default_openretro_host():
    #     return "https"
    return "http"


def openretro_url_prefix():
    scheme, host = openretro_server()
    return "{}://{}".format(scheme, host)


def is_http_url(url):
    return url.startswith("http://") or url.startswith("https://")


# The operating systems (sys.platform) and architectures (platform.machine(),
# lowercase) by the names the downloads use; others are given as they are.
OS_NAMES = {"linux": "Linux", "win32": "Windows", "darwin": "macOS"}
ARCH_NAMES = {
    "x86_64": "x86-64",
    "amd64": "x86-64",
    "aarch64": "ARM64",
    "arm64": "ARM64",
}


def platform_comment(
    system: str = sys.platform, machine: Optional[str] = None
) -> str:
    """The user agent's comment: the operating system and the architecture,
    such as "Linux; x86-64"."""
    if machine is None:
        machine = platform.machine()
    os_name = OS_NAMES.get(system) or _token(platform.system() or system)
    arch = ARCH_NAMES.get(machine.lower()) or _token(machine)
    return f"{os_name}; {arch}"


def _token(text: str) -> str:
    """Text that cannot end the user agent's comment, or "unknown"."""
    return re.sub(r"[^A-Za-z0-9._-]", "", text) or "unknown"


def user_agent() -> str:
    """FS-UAE-Launcher/<version> (<operating system>; <architecture>), the
    same form as FS-UAE's; also for FS-UAE Arcade."""
    from launcher.version import VERSION

    return f"FS-UAE-Launcher/{VERSION} ({platform_comment()})"


def _with_user_agent(kwargs):
    headers = dict(kwargs.get("headers") or {})
    headers.setdefault("User-Agent", user_agent())
    kwargs["headers"] = headers
    return kwargs


def http_get(url, **kwargs) -> requests.Response:
    """requests.get with the launcher's user agent. Every HTTP request goes
    through http_get or http_post (tests/network checks)."""
    return requests.get(url, **_with_user_agent(kwargs))


def http_post(url, data=None, **kwargs) -> requests.Response:
    """requests.post with the launcher's user agent."""
    return requests.post(url, data, **_with_user_agent(kwargs))
