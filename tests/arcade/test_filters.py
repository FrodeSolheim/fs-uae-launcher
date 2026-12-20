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
        cursor = self.database.cursor()
        for i, (name, year, terms) in enumerate(GAMES):
            cursor.execute(
                "INSERT INTO game (id, uuid, name, platform, year, sort_key, have, adult, "
                "published) VALUES (?, ?, ?, 'amiga', ?, ?, 4, 0, 1)",
                (i + 1, "uuid-{0}".format(i), name, year, name.lower()),
            )
            for term in terms + ["y:{0}".format(year)]:
                cursor.execute("INSERT INTO search_term (game, term) VALUES (?, ?)", (i + 1, term))
        self.database.commit()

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

    def test_a_year_lists_its_games(self) -> None:
        self.assertEqual(self.titles(YearMenuItem()), ["1988", "1990", "1991", "1996"])
        self.assertEqual(self.names(YearItem(1990)), ["Gauntlet II", "Turrican"])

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
