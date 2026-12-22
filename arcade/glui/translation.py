"""Game descriptions in the launcher's language, translated by MyMemory (mymemory.translated.net)
and kept in the cache directory, when arcade_translate_descriptions is on."""

import hashlib
import logging
import math
import os
import re
import threading
from functools import lru_cache

from arcade.glui.render import Render
from fsbc import settings
from fsgs.FSGSDirectories import FSGSDirectories
from fsgs.network import http_post
from fsgs.option import Option
from fsui.qt import QLocale

logger = logging.getLogger("arcade")

TRANSLATE_URL = "https://api.mymemory.translated.net/get"
TRANSLATE_TIMEOUT = 10
PIECE_LENGTH = 450
SOURCE_LANGUAGE = "en"
UNTRANSLATED_LANGUAGES = ("", "c", SOURCE_LANGUAGE)
BREAK_RE = re.compile(r"(\s*\n\s*|(?<=[.!?\u2026])[ \t]+)")


def target_language(language, system_language):
    """The language code for the launcher's language, or for the system's when the launcher's is
    automatic; "" for English, which the game database is written in."""
    code = (language or system_language or "").split("_")[0].split(".")[0].lower()
    return "" if code in UNTRANSLATED_LANGUAGES else code


def text_pieces(text, limit=PIECE_LENGTH):
    """text as (piece, separator) pairs: pieces of at most limit characters (MyMemory translates
    500 at a time), cut between sentences or lines, or between the words of a longer sentence,
    each with the white space that follows it. The pieces have about the same length: MyMemory
    answers a short piece from its translation memory, which its users fill."""
    units = []
    parts = BREAK_RE.split(text)
    for sentence, separator in zip(parts[0::2], parts[1::2] + [""], strict=True):
        while len(sentence) > limit:
            cut = sentence.rfind(" ", 1, limit + 1)
            if cut < 1:
                cut = limit
            rest = sentence[cut:]
            words = rest.lstrip(" ")
            units.append((sentence[:cut], rest[: len(rest) - len(words)]))
            sentence = words
        units.append((sentence, separator))
    target = math.ceil(len(text) / math.ceil(len(text) / limit)) if text else 0
    pieces = []
    for unit, separator in units:
        if (
            pieces
            and len(pieces[-1][0]) < target
            and len(pieces[-1][0]) + len(pieces[-1][1]) + len(unit) <= limit
        ):
            piece, between = pieces[-1]
            pieces[-1] = (piece + between + unit, separator)
        else:
            pieces.append((unit, separator))
    return pieces


def machine_translation(answer):
    """MyMemory's machine translation when it gives one, else its first answer, which can come
    from its translation memory: its users fill it, sometimes with another language or junk."""
    for match in answer.get("matches") or []:
        if match.get("created-by") == "MT!" and match.get("translation"):
            return match["translation"]
    return answer["responseData"]["translatedText"]


def start_thread(function):
    threading.Thread(target=function, name="ArcadeTranslationThread", daemon=True).start()


class Translator:
    """translation(text) answers at once: the translation when it is known or in the cache, None
    while it is asked from MyMemory in the background, text itself when it cannot be translated.
    on_done is called once a translation asked from MyMemory is known. MyMemory translates 5,000
    characters a day for nothing, 50,000 with an e-mail address."""

    def __init__(self, language, directory, on_done, email="", post=http_post, start=start_thread):
        self.language = language
        self.directory = directory
        self.on_done = on_done
        self.email = email
        self.post = post
        self.start = start
        self.translations = {}
        self.lock = threading.Lock()

    def translation(self, text):
        if not text:
            return text
        with self.lock:
            if text in self.translations:
                return self.translations[text]
        translation = self.cached(text)
        with self.lock:
            self.translations[text] = translation
        if translation is None:
            self.start(lambda: self.translate(text))
        return translation

    def path(self, text):
        name = hashlib.sha1(text.encode("UTF-8")).hexdigest() + ".txt"
        return os.path.join(self.directory, self.language, name)

    def cached(self, text):
        try:
            with open(self.path(text), encoding="UTF-8") as f:
                return f.read()
        except (OSError, UnicodeError):
            return None

    def translate(self, text):
        translation = self.download(text, self.path(text))
        with self.lock:
            self.translations[text] = translation
        self.on_done()

    def download(self, text, path):
        try:
            translation = "".join(
                self.translate_piece(piece) + separator for piece, separator in text_pieces(text)
            )
        except (OSError, ValueError, KeyError, TypeError) as error:
            message = str(error).replace(self.email, "<e-mail>") if self.email else error
            logger.warning(
                "Could not translate a game description into %s: %s", self.language, message
            )
            return text
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".partial", "w", encoding="UTF-8") as f:
                f.write(translation)
            os.replace(path + ".partial", path)
        except OSError:
            logger.exception("Could not keep a translation in %s", path)
        return translation

    def translate_piece(self, piece):
        if not piece.strip():
            return piece
        data = {"q": piece, "langpair": f"{SOURCE_LANGUAGE}|{self.language}"}
        if self.email:
            data["de"] = self.email
        response = self.post(TRANSLATE_URL, data, timeout=TRANSLATE_TIMEOUT)
        response.raise_for_status()
        answer = response.json()
        if str(answer.get("responseStatus")) != "200" or answer.get("quotaFinished"):
            raise ValueError(
                answer.get("responseDetails") or answer["responseData"]["translatedText"]
            )
        translation = machine_translation(answer)
        if not translation:
            raise ValueError("empty translation")
        return translation


def redraw():
    Render.get().dirty = True


@lru_cache()
def description_translator():
    if settings.get(Option.ARCADE_TRANSLATE_DESCRIPTIONS) != "1":
        return None
    language = target_language(settings.get(Option.LANGUAGE), QLocale.system().name())
    if not language:
        return None
    directory = os.path.join(FSGSDirectories.get_cache_dir(), "Translations")
    email = settings.get(Option.ARCADE_TRANSLATION_EMAIL).strip()
    return Translator(language, directory, redraw, email=email)


def translated_description(text):
    """The game's description in the launcher's language; None while it is being translated."""
    translator = description_translator()
    return translator.translation(text) if translator else text
