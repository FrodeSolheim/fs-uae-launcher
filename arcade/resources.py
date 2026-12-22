import logging
import unicodedata

from fsbc.resources import Resources as BaseResources
from launcher import i18n

logger = logging.getLogger("arcade")

LATIN_LIMIT = 0x250


def is_latin(letter):
    return all(
        ord(c) < LATIN_LIMIT or unicodedata.combining(c)
        for c in unicodedata.normalize("NFKD", letter)
    )


def drawable_translation(msg, translation):
    """The translation, unless it has letters of another alphabet than the Latin one (Greek,
    Cyrillic...), which Arcade's bitmap fonts do not draw: English is better than "?"."""
    if all(is_latin(c) for c in translation if c.isalpha()):
        return translation
    return msg


def gettext(msg):
    """msg in the launcher's language."""
    msg = str(msg)
    return drawable_translation(msg, i18n.gettext(msg)) if msg else msg


def ngettext(n, msg1, msg2):
    return str(msg1) if n == 1 else str(msg2)


class Resources(BaseResources):
    def __init__(self, package):
        BaseResources.__init__(self, package, "res")
        self.req = package

    def resource_pil_image(self, resource):
        # resource_name = encode_path(u'res/' + resource_name)
        # return resource_pil_image(self.req, resource_name)
        stream = self.stream(resource)
        # noinspection PyUnresolvedReferences
        from PIL import Image

        return Image.open(stream)

    def resource_qt_image(self, resource):
        from fsui.qt import QImage

        stream = self.stream(resource)
        im = QImage()
        im.loadFromData(stream.read())
        return im

    def resource_stream(self, resource):
        return self.stream(resource)

    def resource_filename(self, resource):
        return self.path(resource)


resources = Resources("arcade")
