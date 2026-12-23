"""FS-UAE Arcade's interface in the launcher's language: its texts are looked up in the
launcher's catalogs, and its bitmap fonts draw the letters they have no glyph for as
their unaccented letters. Run from the repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import ast
import re
import unittest
from pathlib import Path
from unittest import mock

from arcade import resources
from arcade.glui.font import BitmapFont
from arcade.option import Option
from fsbc.application import Application
from fsgs.amiga.fsuaeamigadriver import AMIGA_PORTS

REPO_DIR = Path(__file__).resolve().parents[2]
FONTS = ("title_font", "menu_font")
FRENCH = {"Play Game": "Jouer"}


def catalog(language):
    """The single-line entries of a po file, as {msgid: msgstr}."""
    text = (REPO_DIR / "po" / f"{language}.po").read_text(encoding="UTF-8")
    pairs = re.findall(r'^msgid (".+")\nmsgstr (".+")$', text, re.M)
    return {ast.literal_eval(msgid): ast.literal_eval(msgstr) for msgid, msgstr in pairs}


def arcade_texts():
    """The texts Arcade passes to gettext."""
    texts = set()
    for path in (REPO_DIR / "arcade").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="UTF-8"))):
            if (
                isinstance(node, ast.Call)
                and getattr(node.func, "id", None) == "gettext"
                and node.args
                and isinstance(node.args[0], ast.Constant)
            ):
                texts.add(node.args[0].value)
    return texts


def undrawable_letters(font, text):
    return "".join(c for c in text if c.isalpha() and font.drawable(c) == "?")


def translated(translations):
    return mock.patch.object(
        resources.i18n, "gettext", side_effect=lambda msg: translations.get(msg, msg)
    )


class GettextTest(unittest.TestCase):
    def test_text_in_the_launchers_language(self):
        with translated(FRENCH):
            self.assertEqual("Jouer", resources.gettext("Play Game"))

    def test_arcade_texts_are_translated(self):
        with translated(FRENCH):
            self.assertEqual("Jouer", Option.create_play_option().title)

    def test_empty_text_is_not_the_catalog_header(self):
        with translated({"": "Project-Id-Version: fs-uae-launcher"}):
            self.assertEqual("", resources.gettext(""))

    def test_latin_letters_of_any_language(self):
        for text in ("Année", "Œuvres complètes", "Główne", "Başla", "\u2190 Lire la suite"):
            with self.subTest(text=text), translated({"Play Game": text}):
                self.assertEqual(text, resources.gettext("Play Game"))

    def test_amiga_ports_in_french(self):
        french = catalog("fr")
        names = [port["description"] for port in AMIGA_PORTS]
        names += [type_["description"] for port in AMIGA_PORTS for type_ in port["types"]]
        for name in names:
            with self.subTest(name=name):
                self.assertTrue(french.get(name))

    def test_other_alphabets_stay_in_english(self):
        for text in ("Играть", "Παιχνίδι"):
            with self.subTest(text=text), translated({"Play Game": text}):
                self.assertEqual("Play Game", resources.gettext("Play Game"))


class BitmapFontTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = None if Application.instance() else Application("fs-uae-launcher")
        with mock.patch("arcade.glui.font.Texture"):
            cls.fonts = [BitmapFont(name) for name in FONTS]

    @classmethod
    def tearDownClass(cls):
        if cls.application:
            cls.application.destroy()

    def test_letters_with_a_glyph(self):
        for font in self.fonts:
            self.assertEqual("Année Éducatif Ça", font.drawable("Année Éducatif Ça"))

    def test_accented_letters_without_a_glyph(self):
        for font in self.fonts:
            self.assertEqual("Etre Ile Sur", font.drawable("Être Île Sûr"))
            self.assertEqual(font.measure("Etre"), font.measure("Être"))

    def test_letters_and_punctuation_without_a_glyph(self):
        for font in self.fonts:
            self.assertEqual('OEuvre "x" l\'a ...', font.drawable("Œuvre «x» l\u2019a \u2026"))

    def test_characters_it_cannot_draw(self):
        for font in self.fonts:
            self.assertEqual("? ?", font.drawable("\u0416 \u2190"))

    def test_spaces(self):
        for font in self.fonts:
            self.assertEqual("Recherche\u00a0: x", font.drawable("Recherche\u00a0: x"))

    def test_french_interface(self):
        french = catalog("fr")
        texts = [french[text] for text in arcade_texts() if french.get(text)]
        self.assertTrue(texts)
        for text in texts:
            for font in self.fonts:
                with self.subTest(text=text):
                    self.assertEqual(text, resources.drawable_translation("", text))
                    self.assertEqual("", undrawable_letters(font, text))


if __name__ == "__main__":
    unittest.main()
