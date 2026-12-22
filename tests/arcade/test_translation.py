"""FS-UAE Arcade's game descriptions translated into the launcher's language by MyMemory, when
arcade_translate_descriptions is on, and kept in the cache directory. Run from the repository's
root with:

python3 -m unittest discover -s tests/arcade -v
"""

import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from arcade.glui import translation
from arcade.glui.font import Font
from arcade.glui.gameinfo import wrap_text
from arcade.glui.gamemenu import GameInfoPanel
from arcade.glui.render import Render
from arcade.glui.translation import Translator, target_language, text_pieces
from fsgs.amiga.launchhandler import LaunchHandler

DESCRIPTION = "A game.\n\n\u2022 One\n\u2022 Two"
FRENCH = {"A game.\n\n\u2022 One\n\u2022 Two": "Un jeu.\n\n\u2022 Un\n\u2022 Deux"}


def answer(translated, status=200, details="", quota_finished=False, matches=None):
    """MyMemory's answer to a translation request."""
    return SimpleNamespace(
        raise_for_status=lambda: None,
        json=lambda: {
            "responseData": {"translatedText": translated},
            "responseStatus": status,
            "responseDetails": details,
            "quotaFinished": quota_finished,
            "matches": matches or [],
        },
    )


def mymemory(translations):
    def post(url, data, timeout):
        return answer(translations[data["q"]])

    return mock.Mock(side_effect=post)


class TargetLanguageTestCase(unittest.TestCase):
    def test_the_launchers_language_comes_first(self) -> None:
        self.assertEqual(target_language("fr", "de_DE"), "fr")
        self.assertEqual(target_language("pt_BR", "de_DE"), "pt")

    def test_automatic_takes_the_systems_language(self) -> None:
        self.assertEqual(target_language("", "de_DE"), "de")
        self.assertEqual(target_language("", "fr_FR.UTF-8"), "fr")

    def test_english_needs_no_translation(self) -> None:
        for language, system in [("en", "fr_FR"), ("", "en_US"), ("", "C"), ("", "")]:
            with self.subTest(language=language, system=system):
                self.assertEqual(target_language(language, system), "")


class TextPiecesTestCase(unittest.TestCase):
    def test_a_short_text_is_one_piece(self) -> None:
        self.assertEqual(text_pieces(DESCRIPTION, 40), [(DESCRIPTION, "")])

    def test_pieces_are_cut_between_sentences_and_lines(self) -> None:
        text = "First one. Second one!\n\nThird one? Fourth."
        self.assertEqual(
            text_pieces(text, 25),
            [("First one. Second one!", "\n\n"), ("Third one? Fourth.", "")],
        )

    def test_a_longer_sentence_is_cut_between_words(self) -> None:
        self.assertEqual(
            text_pieces("aaaa bbbb cccc dddd", 10),
            [("aaaa bbbb", " "), ("cccc dddd", "")],
        )
        self.assertEqual(text_pieces("abcdefghijkl", 5), [("abcde", ""), ("fghij", ""), ("kl", "")])

    def test_the_pieces_have_about_the_same_length(self) -> None:
        text = "One. " * 100 + "Two."
        self.assertEqual([len(piece) for piece, _ in text_pieces(text, 450)], [254, 249])

    def test_the_pieces_and_separators_make_the_text(self) -> None:
        text = (
            "Escape from Colditz.  It was feared!\n\n\u2022 A map.\n\u2022 Four characters. "
            + "word " * 40
            + "\n\nThe end\u2026 Really."
        )
        for limit in (10, 30, 100, 450):
            with self.subTest(limit=limit):
                pieces = text_pieces(text, limit)
                self.assertEqual("".join(piece + separator for piece, separator in pieces), text)
                self.assertTrue(all(len(piece) <= limit for piece, _ in pieces))


class TranslatorTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name
        self.done = []
        self.started = []

    def translator(self, post, email=""):
        return Translator(
            "fr",
            self.directory,
            lambda: self.done.append(True),
            email=email,
            post=post,
            start=self.started.append,
        )

    def test_a_description_is_asked_once_in_the_background_then_kept(self) -> None:
        post = mymemory(FRENCH)
        translator = self.translator(post)
        self.assertIsNone(translator.translation(DESCRIPTION))
        self.assertIsNone(translator.translation(DESCRIPTION))
        self.assertEqual(len(self.started), 1)
        self.started[0]()
        self.assertEqual(translator.translation(DESCRIPTION), FRENCH[DESCRIPTION])
        self.assertEqual(self.done, [True])
        (url, data), _ = post.call_args
        self.assertEqual(url, translation.TRANSLATE_URL)
        self.assertEqual(data, {"q": DESCRIPTION, "langpair": "en|fr"})
        again = self.translator(mock.Mock(side_effect=AssertionError("asked again")))
        self.assertEqual(again.translation(DESCRIPTION), FRENCH[DESCRIPTION])
        self.assertEqual(len(self.started), 1)

    def test_a_long_description_is_asked_in_pieces(self) -> None:
        text = "One. " * 100 + "Two."
        post = mock.Mock(side_effect=lambda url, data, timeout: answer(data["q"].upper()))
        translator = self.translator(post)
        translator.translation(text)
        self.started[0]()
        self.assertEqual(translator.translation(text), text.upper())
        self.assertEqual(post.call_count, 2)

    def test_the_machine_translation_comes_before_the_translation_memory(self) -> None:
        matches = [
            {"translation": "Quelle: Wikipedia", "created-by": "Public_Corpora"},
            {"translation": "Source : Wikip\u00e9dia", "created-by": "MT!"},
        ]
        translator = self.translator(
            mock.Mock(return_value=answer("Quelle: Wikipedia", matches=matches))
        )
        translator.translation("Source: Wikipedia")
        self.started[0]()
        self.assertEqual(translator.translation("Source: Wikipedia"), "Source : Wikip\u00e9dia")

    def test_the_email_address_is_given_when_there_is_one(self) -> None:
        post = mymemory(FRENCH)
        translator = self.translator(post, email="someone@example.com")
        translator.translation(DESCRIPTION)
        self.started[0]()
        (_, data), _ = post.call_args
        self.assertEqual(data["de"], "someone@example.com")

    def test_the_email_address_is_not_logged(self) -> None:
        error = OSError("refused for someone@example.com")
        translator = self.translator(mock.Mock(side_effect=error), email="someone@example.com")
        translator.translation(DESCRIPTION)
        with self.assertLogs("arcade", "WARNING") as logs:
            self.started[0]()
        self.assertNotIn("someone@example.com", "".join(logs.output))

    def test_the_email_address_is_not_given_to_the_emulator(self) -> None:
        config = {"arcade_translation_email": "someone@example.com", "amiga_model": "A500"}
        handler = LaunchHandler(mock.Mock(), "Game", config, {})
        self.assertNotIn("arcade_translation_email", handler.config)
        self.assertEqual(handler.config["amiga_model"], "A500")

    def test_a_failed_translation_leaves_the_description_as_it_is(self) -> None:
        for post in [
            mock.Mock(side_effect=OSError("offline")),
            mock.Mock(return_value=answer("MYMEMORY WARNING", status=429, details="quota")),
            mock.Mock(return_value=answer("MYMEMORY WARNING", quota_finished=True)),
            mock.Mock(return_value=answer("")),
        ]:
            with self.subTest(post=post):
                self.started.clear()
                translator = self.translator(post)
                translator.translation(DESCRIPTION)
                with self.assertLogs("arcade", "WARNING"):
                    self.started[0]()
                self.assertEqual(translator.translation(DESCRIPTION), DESCRIPTION)
                self.assertEqual(os.listdir(self.directory), [])

    def test_an_empty_description_needs_nothing(self) -> None:
        translator = self.translator(mock.Mock())
        self.assertEqual(translator.translation(""), "")
        self.assertEqual(self.started, [])


class DescriptionTranslatorTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.addCleanup(translation.description_translator.cache_clear)

    def translator(self, values):
        translation.description_translator.cache_clear()
        with (
            mock.patch.object(
                translation.settings, "get", side_effect=lambda key: values.get(key, "")
            ),
            mock.patch.object(translation.FSGSDirectories, "get_cache_dir", return_value="/cache"),
        ):
            return translation.description_translator()

    def test_descriptions_are_translated_only_when_the_option_is_on(self) -> None:
        self.assertIsNone(self.translator({"language": "fr"}))
        self.assertEqual(translation.translated_description(DESCRIPTION), DESCRIPTION)

    def test_they_are_translated_into_the_launchers_language(self) -> None:
        translator = self.translator(
            {
                "arcade_translate_descriptions": "1",
                "arcade_translation_email": " someone@example.com ",
                "language": "fr",
            }
        )
        self.assertEqual(translator.language, "fr")
        self.assertEqual(translator.email, "someone@example.com")
        self.assertEqual(translator.directory, os.path.join("/cache", "Translations"))

    def test_not_into_english(self) -> None:
        self.assertIsNone(self.translator({"arcade_translate_descriptions": "1", "language": "en"}))


class TranslatedPanelTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.translations = {}
        font = SimpleNamespace(size=20)
        render = SimpleNamespace(measure_text=lambda text, font: (10 * len(text), 20))
        for patch in [
            mock.patch.object(Font, "list_subtitle_font", font),
            mock.patch.object(Font, "main_path_font", font),
            mock.patch.object(Render, "get", return_value=render),
            mock.patch(
                "arcade.glui.gamemenu.translated_description",
                side_effect=lambda text: self.translations.get(text) if text else text,
            ),
        ]:
            patch.start()
            self.addCleanup(patch.stop)

    def test_the_panel_shows_the_translation_once_it_is_known(self) -> None:
        panel = GameInfoPanel()
        values = {"description": "A game.", "publisher": "Lankhor"}
        panel.layout(values)
        self.assertEqual(panel.rows, [("Publisher", "Lankhor")])
        self.assertEqual(panel.lines, [])
        self.assertTrue(panel.translating)
        self.translations["A game."] = "Un jeu."
        panel.layout(values)
        self.assertEqual(panel.lines, ["Un jeu."])
        self.assertFalse(panel.translating)

    def test_a_game_without_description_is_not_being_translated(self) -> None:
        panel = GameInfoPanel()
        panel.layout({"publisher": "Lankhor"})
        self.assertEqual(panel.lines, [])
        self.assertFalse(panel.translating)

    def test_the_next_game_does_not_keep_the_previous_description(self) -> None:
        self.translations["A game."] = "Un jeu."
        panel = GameInfoPanel()
        panel.layout({"description": "A game."})
        panel.layout({"description": "Another game."})
        self.assertEqual(panel.lines, [])
        self.assertTrue(panel.translating)

    def test_a_non_breaking_space_keeps_its_words_together(self) -> None:
        self.assertEqual(
            wrap_text("Il a dit \u00ab\u00a0vas-y\u00a0\u00bb", 13, len),
            ["Il a dit", "\u00ab\u00a0vas-y\u00a0\u00bb"],
        )


if __name__ == "__main__":
    unittest.main()
