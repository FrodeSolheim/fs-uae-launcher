"""FS-UAE Arcade's image loader, with a stand-in for the server. Run from the repository's
root with:

python3 -m unittest discover -s tests/arcade -v
"""

import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import requests

from arcade.glui import imageloader
from arcade.glui.imageloader import ImageLoader, load_image
from arcade.glui.texturemanager import TextureManager
from fsgs.FSGSDirectories import FSGSDirectories
from fsui.qt import QImage

SIZE_ARG = "?s=1x"
WAIT_SECONDS = 10


def image_path(name: str) -> str:
    return "sha1:" + name + SIZE_ARG


class ImageLoaderTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.requests: list[str] = []
        self.patch(FSGSDirectories, "images_dir", return_value=str(self.temp))
        self.patch(
            FSGSDirectories, "images_dir_for_sha1", side_effect=lambda sha1: str(self.temp / sha1)
        )
        self.patch(imageloader, "openretro_url_prefix", return_value="https://server")
        self.patch(imageloader, "http_get", side_effect=self.http_get)
        self.patch(imageloader, "error_set", new=set())
        self.answers = {}
        image = QImage(2, 3, QImage.Format.Format_ARGB32)
        image.fill(0)
        image.save(str(self.temp / "image.png"))
        self.png = (self.temp / "image.png").read_bytes()

    def patch(self, target, name, **kwargs) -> None:
        patcher = mock.patch.object(target, name, **kwargs)
        patcher.start()
        self.addCleanup(patcher.stop)

    def http_get(self, url, **kwargs):
        self.assertIn("timeout", kwargs)
        name = url.rsplit("/", 1)[1].split("?")[0]
        self.requests.append(name)
        answer = self.answers.get(name)
        if answer:
            answer()
        response = mock.Mock()
        response.iter_content.return_value = [self.png]
        return response

    @staticmethod
    def raise_error(error):
        def answer():
            raise error

        return answer

    def test_a_slow_image_does_not_hold_up_the_others(self) -> None:
        released = threading.Event()
        self.answers["slow"] = lambda: released.wait(WAIT_SECONDS)
        self.patch(TextureManager, "_instance", new=TextureManager())
        manager = TextureManager.get()
        manager.load_images([image_path("slow"), image_path("fast")])
        loader = ImageLoader()
        loader.start()
        try:
            deadline = time.monotonic() + WAIT_SECONDS / 2
            while manager.image_dict[image_path("fast")][0] is False:
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.01)
            self.assertIs(manager.image_dict[image_path("slow")][0], False)
        finally:
            released.set()
            loader.stop()
            for thread in threading.enumerate():
                if thread.name.startswith("GameCenterImageLoaderThread"):
                    thread.join(WAIT_SECONDS)
        self.assertEqual(sorted(self.requests), ["fast", "slow"])

    def test_an_image_the_server_does_not_have_is_asked_for_once(self) -> None:
        self.answers["missing"] = self.raise_error(requests.HTTPError("404"))
        for _ in range(2):
            self.assertEqual(load_image(image_path("missing")), (None, (0, 0)))
        self.assertEqual(self.requests, ["missing"])

    def test_an_image_without_an_answer_is_asked_for_again(self) -> None:
        self.answers["late"] = self.raise_error(requests.Timeout())
        self.assertEqual(load_image(image_path("late")), (None, (0, 0)))
        del self.answers["late"]
        self.assertEqual(load_image(image_path("late"))[1], (2, 3))
        self.assertEqual(self.requests, ["late", "late"])
