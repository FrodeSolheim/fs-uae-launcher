"""The Genre, Year and Players filters of FS-UAE Arcade, on a real Launcher database. Run from
the repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from arcade.glui import items as items_module
from arcade.glui.items import (
    GenreItem,
    GenreMenuItem,
    LetterItem,
    MenuItem,
    PlayersItem,
    PlayersMenuItem,
    YearItem,
    YearMenuItem,
)
from fsgs.Database import Database

GAMES = [
    ("Gauntlet II", 1990, ["l:g", "t:action", "t:shooter", "p:2", "p:2s", "p:4", "p:4s"]),
    ("Lemmings", 1991, ["l:l", "t:puzzle", "p:2", "p:2s"]),
    ("Pac-Mania", 1988, ["l:p", "t:maze", "t:arcade", "p:1"]),
    ("Slam Tilt", 1996, ["l:s", "t:pinball", "p:2", "p:4"]),
    ("Turrican", 1990, ["l:t", "t:shooter", "t:platform", "p:1"]),
]
UNKNOWN_YEAR_GAMES = [
    ("Hoversprint", 1, ["l:h", "t:racing", "p:1", "y:1"]),
    ("Ninja", 0, ["l:n"]),
    ("Runners", "1993 - 1995", ["l:r", "t:adventure", "p:1", "y:1993 - 1995"]),
]


class ItemList:
    def __init__(self) -> None:
        self.items = []

    def update_path(self, menu_path) -> None:
        pass

    def append(self, item) -> None:
        self.items.append(item)


class FiltersTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        database_path = str(Path(temp.name) / "Launcher.sqlite")
        get_path = mock.patch.object(Database, "get_path", return_value=database_path)
        get_path.start()
        self.addCleanup(get_path.stop)
        settings = {"database_show_adult": "0", "database_show_unpublished": "0"}
        database_module = sys.modules[Database.__module__]
        app = mock.patch.object(database_module, "app", SimpleNamespace(settings=settings))
        app.start()
        self.addCleanup(app.stop)
        create_item_menu = mock.patch.object(
            items_module, "create_item_menu", side_effect=lambda name: ItemList()
        )
        create_item_menu.start()
        self.addCleanup(create_item_menu.stop)
        self.database = Database(Database.SENTINEL)
        self.database.init()
        thread_local = mock.patch.object(
            Database, "thread_local", SimpleNamespace(database=self.database)
        )
        thread_local.start()
        self.addCleanup(thread_local.stop)
        for name, year, terms in GAMES:
            self.add_game(name, year, terms + ["y:{0}".format(year)])

    def add_game(self, name, year, terms) -> None:
        cursor = self.database.cursor()
        cursor.execute(
            "INSERT INTO game (uuid, name, platform, year, sort_key, have, adult, published) "
            "VALUES (?, ?, 'amiga', ?, ?, 4, 0, 1)",
            ("uuid-" + name, name, year, name.lower()),
        )
        game_id = cursor.lastrowid
        for term in terms:
            cursor.execute("INSERT INTO search_term (game, term) VALUES (?, ?)", (game_id, term))
        self.database.commit()

    def add_games_with_unknown_years(self) -> None:
        for name, year, terms in UNKNOWN_YEAR_GAMES:
            self.add_game(name, year, terms)

    @staticmethod
    def names(item, path=()) -> list[str]:
        return [game.title for game in item.generate_game_items(list(path) + [item])]

    @staticmethod
    def titles(category, path=()) -> list[str]:
        menu = SimpleNamespace(selected_item=category, parents=[])
        with mock.patch.object(category, "create_menu_path", return_value=list(path) + [category]):
            return [item.title for item in category.activate(menu).items]

    def test_a_genre_lists_its_games(self) -> None:
        self.assertEqual(self.names(GenreItem("shooter", "Shooter")), ["Gauntlet II", "Turrican"])

    def test_only_the_genres_of_the_current_games_are_offered(self) -> None:
        self.assertEqual(
            self.titles(GenreMenuItem()),
            ["Action", "Arcade", "Maze", "Pinball", "Platform", "Puzzle", "Shooter"],
        )
        self.assertEqual(self.titles(GenreMenuItem(), [LetterItem("T")]), ["Platform", "Shooter"])

    def test_a_game_shows_its_genres(self) -> None:
        genres = {
            game.title: game.genres
            for letter in "GPN"
            for game in LetterItem(letter).generate_game_items([LetterItem(letter)])
        }
        self.add_games_with_unknown_years()
        self.assertEqual(
            genres, {"Gauntlet II": ["Action", "Shooter"], "Pac-Mania": ["Arcade", "Maze"]}
        )
        ninja = LetterItem("N").generate_game_items([LetterItem("N")])
        self.assertEqual([game.genres for game in ninja], [[]])

    def test_a_year_lists_its_games(self) -> None:
        self.assertEqual(self.titles(YearMenuItem()), ["1988", "1990", "1991", "1996"])
        self.assertEqual(self.names(YearItem(1990)), ["Gauntlet II", "Turrican"])

    def test_unknown_years_are_not_offered(self) -> None:
        self.add_games_with_unknown_years()
        self.assertEqual(self.titles(YearMenuItem()), ["1988", "1990", "1991", "1996"])

    def test_a_game_does_not_show_an_unknown_year(self) -> None:
        self.add_games_with_unknown_years()
        years = {
            game.title: game.year
            for letter in "HNRT"
            for game in LetterItem(letter).generate_game_items([LetterItem(letter)])
        }
        self.assertEqual(
            years,
            {
                "Hoversprint": None,
                "Ninja": None,
                "Runners": "1993 - 1995",
                "Turrican": 1990,
            },
        )

    def test_a_filter_without_choices_is_left_out(self) -> None:
        self.add_games_with_unknown_years()
        filters = (GenreMenuItem, YearMenuItem, PlayersMenuItem)
        for letter, offered in {
            "T": ["Genre", "Year", "Players"],
            "H": ["Genre", "Players"],
            "N": [],
        }.items():
            items = MenuItem().generate_category_items([LetterItem(letter)])
            titles = [item.title for item in items if isinstance(item, filters)]
            self.assertEqual(titles, offered)

    def test_the_players_filter_counts_players_at_once_separately(self) -> None:
        self.assertEqual(
            self.titles(PlayersMenuItem()),
            ["1 Player", "2 Players", "2 Players at Once", "4 Players", "4 Players at Once"],
        )
        self.assertEqual(self.names(PlayersItem("2s", "")), ["Gauntlet II", "Lemmings"])
        self.assertEqual(self.names(PlayersItem("4", "")), ["Gauntlet II", "Slam Tilt"])

    def test_a_chosen_genre_is_not_offered_again(self) -> None:
        category_filter = GenreItem("shooter", "Shooter").get_category_filter()
        self.assertFalse(category_filter(GenreMenuItem()))
        self.assertTrue(category_filter(YearMenuItem()))
