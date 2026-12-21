import os
import threading
import time
from functools import lru_cache
from uuid import uuid4
from zipfile import ZipFile

from requests.exceptions import ConnectionError, Timeout

from arcade.glui.texturemanager import TextureManager
from arcade.resources import logger
from fsgs.FSGSDirectories import FSGSDirectories
from fsgs.network import http_get, openretro_url_prefix
from fsui.qt import QImage

LOADER_THREAD_COUNT = 4
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 20

error_set = set()


@lru_cache()
def get_cache_zip_for_sha1(sha1):
    zip_path = os.path.join(FSGSDirectories.images_dir(), sha1[:2] + ".zip")
    try:
        return ZipFile(zip_path, "r")
    except Exception:
        return None


def get_file_for_sha1_cached(sha1, size_arg, cache_ext):
    cache_zip = get_cache_zip_for_sha1(sha1)
    if cache_zip is not None:
        try:
            return cache_zip.open("{}/{}{}".format(sha1[:2], sha1, cache_ext))
        except KeyError:
            pass
    cache_dir = FSGSDirectories.images_dir_for_sha1(sha1)
    cache_file = os.path.join(cache_dir, sha1 + cache_ext)
    if os.path.exists(cache_file):
        # An old bug made it possible for 0-byte files to exist, so
        # we check for that here...
        if os.path.getsize(cache_file) > 0:
            return cache_file

    url = "{}/image/{}{}".format(openretro_url_prefix(), sha1, size_arg)
    print("[IMAGES]", url)

    r = http_get(url, stream=True, timeout=(CONNECT_TIMEOUT, READ_TIMEOUT))
    try:
        r.raise_for_status()
        cache_file_partial = "{}.{}.partial".format(cache_file, str(uuid4())[:8])
        os.makedirs(os.path.dirname(cache_file_partial), exist_ok=True)
        with open(cache_file_partial, "wb") as f:
            for chunk in r.iter_content(chunk_size=65536):
                f.write(chunk)
    finally:
        r.close()
    os.rename(cache_file_partial, cache_file)
    return cache_file


def get_file_for_sha1(sha1):
    sha1, size_arg = sha1.split("?")
    if size_arg == "s=1x":
        cache_ext = "_1x.png"
    elif size_arg == "s=512&f=jpg":
        cache_ext = "_512.jpg"
    elif size_arg == "w=480&h=640&t=cc&f=jpg":
        cache_ext = "_480x640_cc.jpg"
    else:
        raise Exception("unrecognized size")
    size_arg = "?" + size_arg
    return get_file_for_sha1_cached(sha1, size_arg, cache_ext)


def load_image(relative_path):
    path = ""
    if relative_path in error_set:
        return None, (0, 0)
    try:
        if relative_path.startswith("sha1:"):
            sha1 = relative_path[5:]
            path = get_file_for_sha1(sha1)
        else:
            path = relative_path

        if hasattr(path, "read"):
            im = QImage()
            im.loadFromData(path.read())
        else:
            if not os.path.exists(path):
                return None, (0, 0)
            im = QImage(path)
        if im.format() != QImage.Format.Format_ARGB32:
            im = im.convertToFormat(QImage.Format.Format_ARGB32)
        bits = im.bits()
        try:
            pixels = bits.tobytes()
        except AttributeError:
            bits.setsize(im.sizeInBytes())
            pixels = bytes(bits)
        return pixels, (im.width(), im.height())

    except (ConnectionError, Timeout) as e:
        print("[IMAGES] No answer for", repr(relative_path), repr(e))
        return None, (0, 0)
    except Exception as e:
        print("[IMAGES] Error loading", repr(relative_path), repr(path), repr(e))
        error_set.add(relative_path)
        return None, (0, 0)


class ImageLoader(object):
    _instance = None

    @classmethod
    def get(cls):
        if not cls._instance:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._stop_flag = False
        self._loading = set()

    def start(self):
        self._stop_flag = False
        for i in range(LOADER_THREAD_COUNT):
            threading.Thread(
                target=self.image_loader_thread, name=f"GameCenterImageLoaderThread{i + 1}"
            ).start()

    def image_loader_thread(self):
        logger.debug("[IMAGES] Image loader started")
        tm = TextureManager().get()
        while not self._stop_flag:
            time.sleep(0.01)

            load_ip = self.take_next_image(tm)
            if load_ip:
                pixels, size = load_image(load_ip)
                tm.set_image(load_ip, pixels, size)
                with tm.lock:
                    self._loading.remove(load_ip)

    def take_next_image(self, tm):
        with tm.lock:
            for ip in tm.image_list:
                if tm.image_dict[ip][0] is False and ip not in self._loading:
                    self._loading.add(ip)
                    return ip
        return None

    def stop(self):
        print("[IMAGES] ImageLoader.stop()")
        self._stop_flag = True
