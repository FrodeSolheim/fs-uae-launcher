"""fsgs.download.fetch, the Launcher's download of WHDLoad's support archives
(fsgameutil's Fetch), against HTTP servers on local ports. Run from the
repository's root with:

  python3 -m unittest discover -s tests/download -v
"""

import http.server
import io
import os
import threading
import unittest
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Iterator, List, Optional, Tuple
from unittest import mock

import requests

from fsgameutil.whdloadsupport import FetchNotFound
from fsgs.download import fetch

PROXY_VARIABLES = ["http_proxy", "https_proxy", "all_proxy", "no_proxy"]


@dataclass
class Answer:
    status: int = 200
    body: bytes = b"OK"
    # The Content-Length sent: -1 for the body's, None for none (the body
    # ends when the connection closes).
    length: Optional[int] = -1
    location: str = ""


class Server:
    """An HTTP server on a free local port, in a thread, that answers each
    request with the next of its answers (200 when they run out), and keeps
    the paths and headers it got."""

    def __init__(self, answers: List[Answer]) -> None:
        self.answers = list(answers)
        self.received: List[Tuple[str, dict]] = []
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                server.received.append((self.path, dict(self.headers)))
                answer = server.answers.pop(0) if server.answers else Answer()
                self.send_response(answer.status)
                if answer.location:
                    self.send_header("Location", answer.location)
                length = (
                    len(answer.body) if answer.length == -1 else answer.length
                )
                if length is None:
                    self.close_connection = True
                else:
                    self.send_header("Content-Length", str(length))
                self.end_headers()
                self.wfile.write(answer.body)
                if length is not None and length > len(answer.body):
                    self.close_connection = True

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(
            target=self.httpd.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
        ).start()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class Cancelled(Exception):
    pass


class FetchTest(unittest.TestCase):
    BODY = bytes(range(256)) * 1000  # several pieces

    def setUp(self) -> None:
        # No proxy from the environment the tests run in.
        environ = {
            name: value
            for name, value in os.environ.items()
            if name.lower() not in PROXY_VARIABLES
        }
        patcher = mock.patch.dict(os.environ, environ, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    @contextmanager
    def server(self, *answers: Answer) -> Iterator[Server]:
        server = Server(list(answers))
        try:
            yield server
        finally:
            server.stop()

    def fetch(self, url: str, calls: Optional[list] = None) -> bytes:
        def progress(done: int, total: Optional[int]) -> None:
            if calls is not None:
                calls.append((done, total))

        with io.BytesIO() as file:
            fetch(url, file, progress)
            return file.getvalue()

    def test_the_file_is_written_with_progress(self) -> None:
        calls: list = []
        with self.server(Answer(body=self.BODY)) as server:
            data = self.fetch(server.url + "/file", calls)
        self.assertEqual(data, self.BODY)
        self.assertEqual(calls[0], (0, len(self.BODY)))
        self.assertEqual(calls[-1], (len(self.BODY), len(self.BODY)))
        self.assertGreater(len(calls), 2)
        headers = server.received[0][1]
        self.assertEqual(headers["Accept-Encoding"], "identity")
        self.assertTrue(headers["User-Agent"].startswith("FS-UAE-Launcher/"))

    def test_without_content_length_the_total_is_unknown(self) -> None:
        calls: list = []
        with self.server(Answer(body=self.BODY, length=None)) as server:
            data = self.fetch(server.url + "/file", calls)
        self.assertEqual(data, self.BODY)
        self.assertEqual(calls[-1], (len(self.BODY), None))

    def test_redirects_are_followed_also_to_another_host(self) -> None:
        # So that files.fs-uae.net can send its files from somewhere else.
        for status in [301, 302, 303, 307, 308]:
            with self.subTest(status=status):
                with self.server(Answer(body=self.BODY)) as elsewhere:
                    # 127.0.0.1 and localhost are different hosts to the
                    # client.
                    other = (
                        elsewhere.url.replace("127.0.0.1", "localhost")
                        + "/files/a.lha"
                    )
                    with self.server(
                        Answer(status=status, location=other, body=b"")
                    ) as server:
                        data = self.fetch(server.url + "/Resources/a.lha")
                self.assertEqual(data, self.BODY)
                self.assertEqual(server.received[0][0], "/Resources/a.lha")
                self.assertEqual(elsewhere.received[0][0], "/files/a.lha")

    def test_a_404_raises_fetch_not_found(self) -> None:
        with self.server(Answer(status=404)) as server:
            with self.assertRaises(FetchNotFound):
                self.fetch(server.url + "/missing")

    def test_a_redirect_to_a_missing_file_raises_fetch_not_found(self) -> None:
        with self.server(
            Answer(status=302, location="/b.lha", body=b""),
            Answer(status=404),
        ) as server:
            with self.assertRaises(FetchNotFound):
                self.fetch(server.url + "/a.lha")

    def test_another_error_status_raises_http_error(self) -> None:
        with self.server(Answer(status=503)) as server:
            with self.assertRaises(requests.HTTPError):
                self.fetch(server.url + "/file")

    def test_an_exception_from_progress_cancels(self) -> None:
        def progress(done: int, total: Optional[int]) -> None:
            if done > 0:
                raise Cancelled()

        with self.server(Answer(body=self.BODY)) as server:
            with io.BytesIO() as file:
                with self.assertRaises(Cancelled):
                    fetch(server.url + "/file", file, progress)
                self.assertLess(len(file.getvalue()), len(self.BODY))

    def test_a_short_body_is_an_error(self) -> None:
        with self.server(
            Answer(body=self.BODY[:1000], length=len(self.BODY))
        ) as server:
            with self.assertRaises((requests.RequestException, ValueError)):
                self.fetch(server.url + "/file")


if __name__ == "__main__":
    unittest.main()
