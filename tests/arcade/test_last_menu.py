"""FS-UAE Arcade opens the menu it showed last, on a real Launcher database. Run from the
repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import json
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from arcade.glui import lastmenu, window
from arcade.glui.items import LetterMenuItem, ListItem, ListMenuItem, ShuffleMenuItem
from arcade.glui.menu import Menu
from arcade.glui.state import State
from arcade.glui.topmenu import AddItem
from fsbc.application import Application
from fsgs.Database import Database
from fsgs.favorites import Favorites
from fsgs.FSGSDirectories import FSGSDirectories

GAMES = ["Gauntlet II", "Lemmings", "Tetris", "Turrican"]
FAVORITES_UUID = "c03dd5fe-0e85-4efb-a126-f0e4f40feae6"
FAVORITES = ["Lemmings", "Turrican"]
PUZZLES_UUID = "6a1c1a43-1b52-4c4b-9d3c-6f2a0e1f7b11"


class LastMenuTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.menu_file = Path(temp.name) / lastmenu.LAST_MENU_FILE_NAME
        self.patch(FSGSDirectories, "get_data_dir", mock.Mock(return_value=temp.name))
        self.patch(Database, "get_path", mock.Mock(return_value=temp.name + "/Launcher.sqlite"))
        app_settings = defaultdict(str, {"game-center:top-logo": "0", "game-center:top-clock": "0"})
        self.patch(
            Application, "instance", mock.Mock(return_value=SimpleNamespace(settings=app_settings))
        )
        self.settings = {}
        self.patch(
            lastmenu, "settings", SimpleNamespace(get=lambda key: self.settings.get(key, ""))
        )
        self.database = Database(Database.SENTINEL)
        self.database.init()
        self.patch(Database, "thread_local", SimpleNamespace(database=self.database))
        cursor = self.database.cursor()
        for name in GAMES:
            cursor.execute(
                "INSERT INTO game (uuid, name, platform, year, sort_key, have, adult, published) "
                "VALUES (?, ?, 'amiga', 1990, ?, 4, 0, 1)",
                ("uuid-" + name, name, name.lower()),
            )
            cursor.execute(
                "INSERT INTO search_term (game, term) VALUES (?, ?)",
                (cursor.lastrowid, "l:" + name[0].lower()),
            )
        cursor.execute(
            "INSERT INTO game_list (uuid, name) VALUES (?, 'Favorites')", (FAVORITES_UUID,)
        )
        for position, name in enumerate(FAVORITES):
            cursor.execute(
                "INSERT INTO game_list_game (list_uuid, game_uuid, position) VALUES (?, ?, ?)",
                (FAVORITES_UUID, "uuid-" + name, position),
            )
        cursor.execute("INSERT INTO game_list (uuid, name) VALUES (?, 'Puzzles')", (PUZZLES_UUID,))
        cursor.execute(
            "INSERT INTO game_list_game (list_uuid, game_uuid, position) "
            "VALUES (?, 'uuid-Lemmings', 0)",
            (PUZZLES_UUID,),
        )
        self.database.commit()
        self.patch(Favorites, "_instance", None)
        self.patch(window, "remember_menu", True)
        State.get().history = []

    def patch(self, target, name, value) -> None:
        patcher = mock.patch.object(target, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_sql(self, statement, *args) -> None:
        self.database.cursor().execute(statement, args)
        self.database.commit()

    @staticmethod
    def start():
        """What FS-UAE Arcade does at start, as in window.show."""
        State.get().history = []
        main_menu = window.create_main_menu()
        State.get().history.append(main_menu)
        menu = (
            lastmenu.restore(main_menu, window.enter_menu) if lastmenu.is_enabled() else main_menu
        )
        window.set_current_menu(menu)
        return menu

    @staticmethod
    def select(menu, title):
        menu.set_selected_index([item.title for item in menu.items].index(title), immediate=True)

    @staticmethod
    def open(menu, title):
        LastMenuTestCase.select(menu, title)
        menu.activate()
        return State.get().current_menu

    @staticmethod
    def add_filter(menu, category):
        top_items = menu.top.left + menu.top.right
        add_index = next(i for i, item in enumerate(top_items) if isinstance(item, AddItem))
        menu.top.set_selected_index(add_index, immediate=True)
        menu.top.activate()
        categories = State.get().current_menu
        index = next(i for i, item in enumerate(categories.items) if isinstance(item, category))
        categories.set_selected_index(index, immediate=True)
        categories.activate()
        return State.get().current_menu

    def open_favorites(self):
        return self.add_filter(self.start(), ListItem)

    @staticmethod
    def path():
        return [menu.selected_item.title for menu in State.get().history[1:]]

    @staticmethod
    def titles(menu):
        return [item.title for item in menu.items]

    def test_the_favorites_open_again_on_the_last_game(self) -> None:
        self.select(self.open_favorites(), "Turrican")
        window.save_menu()

        menu = self.start()

        self.assertIs(menu, State.get().current_menu)
        self.assertEqual(self.titles(menu), FAVORITES)
        self.assertEqual(self.path(), ["Favorites", "Turrican"])

    def test_the_path_opens_as_far_as_its_items_still_exist(self) -> None:
        self.open(self.add_filter(self.start(), ListMenuItem), "Puzzles")
        self.run_sql("DELETE FROM game_list WHERE uuid = ?", PUZZLES_UUID)

        menu = self.start()

        self.assertEqual(len(State.get().history), 2)
        self.assertFalse(any(isinstance(item, ListMenuItem) for item in menu.items))

    def test_a_game_gone_from_the_list_leaves_the_list_on_its_first_game(self) -> None:
        self.select(self.open_favorites(), "Turrican")
        window.save_menu()
        self.run_sql("DELETE FROM game_list_game WHERE game_uuid = 'uuid-Turrican'")

        menu = self.start()

        self.assertEqual(self.titles(menu), ["Lemmings"])
        self.assertEqual(self.path(), ["Favorites", "Lemmings"])

    def test_filters_added_one_after_the_other_open_again(self) -> None:
        letter_list = self.open(self.add_filter(self.start(), LetterMenuItem), "T")
        self.select(letter_list, "Turrican")
        self.select(self.add_filter(letter_list, ShuffleMenuItem), "Turrican")
        window.save_menu()

        menu = self.start()

        self.assertEqual(len(State.get().history), 6)
        self.assertEqual(sorted(self.titles(menu)), ["Tetris", "Turrican"])
        self.assertEqual(self.path(), ["Letter", "T", "Turrican", "Shuffle", "Turrican"])
        self.assertIsInstance(State.get().history[4].opening_item, AddItem)

    def test_search_results_keep_the_menu_saved_before(self) -> None:
        self.open_favorites()
        saved = json.loads(self.menu_file.read_text())

        window.create_search_results_menu("tet")

        self.assertEqual(json.loads(self.menu_file.read_text()), saved)
        self.assertEqual(self.titles(self.start()), FAVORITES)

    def test_a_game_menu_saves_the_list_with_its_game_selected(self) -> None:
        favorites = self.open_favorites()
        self.select(favorites, "Turrican")
        game_menu = Menu()
        game_menu.parents = favorites.parents + [favorites]
        window.set_current_menu(game_menu)

        self.start()

        self.assertEqual(self.path(), ["Favorites", "Turrican"])

    def test_nothing_is_opened_again_when_turned_off(self) -> None:
        self.open_favorites()
        self.settings[lastmenu.REMEMBER_MENU_SETTING] = "0"

        self.start()

        self.assertEqual(len(State.get().history), 1)

    def test_an_unreadable_file_opens_the_main_menu(self) -> None:
        self.menu_file.write_text("[1, 2")

        self.start()

        self.assertEqual(len(State.get().history), 1)


if __name__ == "__main__":
    unittest.main()
