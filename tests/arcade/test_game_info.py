"""The information FS-UAE Arcade's game screen shows left of the cover: genre, developer,
publisher, players and a description that scrolls. Run from the repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import unittest
from types import SimpleNamespace
from unittest import mock

from arcade.glui.gameinfo import (
    format_players,
    game_description,
    info_rows,
    shorten,
    wrap_text,
)
from arcade.glui.gamemenu import GameConfigList, GameInfoPanel
from arcade.glui.state import State

BOX_QUOTE = (
    ">As the people of the Bloodwych awake to a new dawn, they find a\xa0\r\n"
    ">stranger in their midst.\r\n\r\n\r\n\r\n"
    ">This unique role-playing fantasy game allows greater interaction. Argue, barter,\xa0\r\n"
    ">- even lie through your teeth!\r\n"
    "> -- <cite>Game Box</cite>\r\n\r\n\r\n"
    "***Bloodwych*** is a dungeon crawler.\r\n\r\n"
    "Source:[Wikipedia](http://en.wikipedia.org/wiki/Bloodwych)"
)
FEATURES = (
    "Features:\r\n\r\n"
    "* Choice of bikes (Enduro and Road)\r\n"
    "* Loads of tracks\r\n"
    "  with jumps\r\n\r\n"
    "1. The multipolar level\r\n"
    "2. The new crises"
)


def measure(text):
    return len(text)


class GameInfoTestCase(unittest.TestCase):
    def test_players_say_how_many_play_together(self) -> None:
        self.assertEqual(format_players("1"), "1")
        self.assertEqual(format_players("1 - 2 (2)"), "1-2, 2 at once")
        self.assertEqual(format_players("1 -2 (1)"), "1-2, taking turns")
        self.assertEqual(format_players("1 - 4 (2)"), "1-4, 2 at once")
        self.assertEqual(format_players(" 2 "), "2")

    def test_rows_show_the_known_genres_and_skip_what_is_missing(self) -> None:
        values = {
            "tags": "adventure, detective, pointandclick",
            "developer": "X-Ample",
            "publisher": "Starbyte",
            "players": "1",
        }
        self.assertEqual(
            info_rows(values),
            [
                ("Genre", "Adventure, Point and Click"),
                ("Developer", "X-Ample"),
                ("Publisher", "Starbyte"),
                ("Players", "1"),
            ],
        )
        self.assertEqual(info_rows({"tags": "crossword", "developer": " "}), [])

    def test_the_description_is_plain_text_in_paragraphs(self) -> None:
        self.assertEqual(
            game_description({"__long_description": BOX_QUOTE}),
            "As the people of the Bloodwych awake to a new dawn, they find a stranger in their "
            "midst.\n\n"
            "This unique role-playing fantasy game allows greater interaction. Argue, barter, - "
            "even lie through your teeth! -- Game Box\n\n"
            "Bloodwych is a dungeon crawler.\n\n"
            "Source:Wikipedia",
        )

    def test_list_items_keep_their_own_lines(self) -> None:
        self.assertEqual(
            game_description({"description": FEATURES}),
            "Features:\n\n"
            "\u2022 Choice of bikes (Enduro and Road)\n"
            "\u2022 Loads of tracks with jumps\n\n"
            "1. The multipolar level\n"
            "2. The new crises",
        )

    def test_the_long_description_comes_first(self) -> None:
        values = {"description": "Short.", "__long_description": "Long."}
        self.assertEqual(game_description(values), "Long.")
        self.assertEqual(game_description({"description": "Short."}), "Short.")
        self.assertEqual(game_description({}), "")

    def test_text_wraps_to_the_width_with_a_blank_line_between_paragraphs(self) -> None:
        self.assertEqual(
            wrap_text("one two three four\n\nfive", 9, measure),
            ["one two", "three", "four", "", "five"],
        )
        self.assertEqual(wrap_text("", 9, measure), [])

    def test_a_long_value_is_shortened(self) -> None:
        self.assertEqual(shorten("Image Works", 20, measure), "Image Works")
        self.assertEqual(
            shorten("Anthony Taglione, Pete James & Philip Taglione", 30, measure),
            "Anthony Taglione, Pete James\u2026",
        )


class GameInfoPanelTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.state = SimpleNamespace(navigatable=None, down_navigatable=None, top_menu="top")
        get = mock.patch.object(State, "get", return_value=self.state)
        get.start()
        self.addCleanup(get.stop)
        self.panel = GameInfoPanel()
        self.panel.lines = ["line {0}".format(i) for i in range(30)]
        self.panel.count = 10
        self.config_list = GameConfigList.__new__(GameConfigList)
        self.config_list.info_panel = self.panel
        self.panel.config_list = self.config_list
        self.state.navigatable = self.config_list

    def test_left_moves_to_a_description_longer_than_the_panel(self) -> None:
        self.config_list.go_left()
        self.assertIs(self.state.navigatable, self.panel)
        self.panel.go_right()
        self.assertIs(self.state.navigatable, self.config_list)

    def test_left_stays_on_the_menu_when_the_description_fits(self) -> None:
        self.panel.lines = self.panel.lines[:10]
        self.config_list.go_left()
        self.assertIs(self.state.navigatable, self.config_list)

    def test_up_and_down_scroll_a_page_at_a_time(self) -> None:
        self.state.navigatable = self.panel
        offsets = []
        for _ in range(3):
            self.panel.go_down()
            offsets.append(self.panel.offset)
        for _ in range(3):
            self.panel.go_up()
            offsets.append(self.panel.offset)
        self.assertEqual(offsets, [9, 18, 20, 11, 2, 0])
        self.assertIs(self.state.navigatable, self.panel)
        self.panel.go_up()
        self.assertEqual(self.state.navigatable, "top")
        self.assertIs(self.state.down_navigatable, self.panel)


if __name__ == "__main__":
    unittest.main()
