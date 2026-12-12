"""The launcher's user agent, FS-UAE-Launcher/<version> (<OS>; <arch>), on
every HTTP request (fsgs/network.py). Run from the repository's root with:

  python3 -m unittest discover -s tests/network -v
"""

import http.server
import os
import re
import subprocess
import threading
import unittest
from pathlib import Path
from typing import List
from unittest import mock

from fsgs import network
from launcher.version import VERSION

REPO_DIR = Path(__file__).resolve().parents[2]
PROXY_VARIABLES = ["http_proxy", "https_proxy", "all_proxy", "no_proxy"]


class Server:
    """An HTTP server on a free local port that answers 200 and keeps the
    headers of each request."""

    def __init__(self) -> None:
        self.headers: List[dict] = []
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def answer(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                if length:
                    self.rfile.read(length)
                server.headers.append(dict(self.headers))
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"OK")

            do_GET = do_POST = answer

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(
            target=self.httpd.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
        ).start()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class UserAgentTest(unittest.TestCase):
    def setUp(self) -> None:
        environ = {
            name: value
            for name, value in os.environ.items()
            if name.lower() not in PROXY_VARIABLES
        }
        patcher = mock.patch.dict(os.environ, environ, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.server = Server()
        self.addCleanup(self.server.stop)

    def test_the_user_agent_names_the_launcher_its_version_and_platform(
        self,
    ) -> None:
        self.assertEqual(
            network.user_agent(),
            f"FS-UAE-Launcher/{VERSION} ({network.platform_comment()})",
        )

    def test_get_and_post_send_it(self) -> None:
        network.http_get(self.server.url + "/a")
        network.http_post(self.server.url + "/b", {"x": "1"})
        for headers in self.server.headers:
            self.assertEqual(headers["User-Agent"], network.user_agent())

    def test_the_callers_headers_are_kept(self) -> None:
        network.http_get(
            self.server.url + "/a", headers={"Accept-Encoding": "identity"}
        )
        [headers] = self.server.headers
        self.assertEqual(headers["Accept-Encoding"], "identity")
        self.assertEqual(headers["User-Agent"], network.user_agent())

    def test_the_platform_is_named_as_the_downloads_name_it(self) -> None:
        for system, machine, comment in [
            ("linux", "x86_64", "Linux; x86-64"),
            ("linux", "aarch64", "Linux; ARM64"),
            ("win32", "AMD64", "Windows; x86-64"),
            ("win32", "ARM64", "Windows; ARM64"),
            ("darwin", "arm64", "macOS; ARM64"),
            ("darwin", "x86_64", "macOS; x86-64"),
        ]:
            with self.subTest(system=system, machine=machine):
                self.assertEqual(
                    network.platform_comment(system, machine), comment
                )

    def test_another_architecture_is_given_as_it_is(self) -> None:
        comment = network.platform_comment
        self.assertEqual(comment("linux", "riscv64"), "Linux; riscv64")
        self.assertEqual(comment("linux", "(odd)"), "Linux; odd")
        self.assertEqual(comment("linux", ""), "Linux; unknown")


# The launcher's own code; the copies and third-party packages are not.
NOT_CHECKED = ("fsgameutil/", "amitools/", "oyoyo/", "tests/")
BARE_REQUEST = re.compile(
    r"\brequests\.(get|post|put|patch|delete|head|options|request|Session|"
    r"session)\b"
)


class NoBareRequestsTest(unittest.TestCase):
    def test_every_request_goes_through_fsgs_network(self) -> None:
        files = subprocess.run(
            ["git", "-C", str(REPO_DIR), "ls-files", "*.py"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.split()
        found = []
        for name in files:
            if name == "fsgs/network.py" or name.startswith(NOT_CHECKED):
                continue
            text = (REPO_DIR / name).read_text(encoding="UTF-8")
            for number, line in enumerate(text.splitlines(), 1):
                if BARE_REQUEST.search(line):
                    found.append(f"{name}:{number}: {line.strip()}")
        self.assertEqual(
            found, [], "use fsgs.network's http_get or http_post instead"
        )


if __name__ == "__main__":
    unittest.main()
