"""Favorites: the Favorites list from openretro.org merged with the games added or removed in
FS-UAE Arcade, kept in Favorites.txt, and the game list that shows them in FS-UAE Arcade and
FS-UAE Launcher. Run from the repository's root with:

python3 -m unittest discover -s tests/favorites -v
"""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from arcade.glui.items import ListItem, MenuItem
from fsgs.Database import Database
from fsgs.favorites import Favorites
from fsgs.FSGSDirectories import FSGSDirectories

PAC_MANIA = "a8f6b6d6-0000-4000-8000-000000000001"
SLAM_TILT = "14745edd-3ec5-5ed9-b39b-9b7460984a78"
ZOOL = "a8f6b6d6-0000-4000-8000-000000000003"
NOT_IN_DATABASE = "a8f6b6d6-0000-4000-8000-000000000004"
REMOTE_FAVORITES = "b1c2d3e4-0000-4000-8000-000000000001"
OTHER_LIST = "b1c2d3e4-0000-4000-8000-000000000002"


class FavoritesTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "Favorites.txt"

    def read(self) -> str:
        return self.path.read_text(encoding="UTF-8")

    def test_no_file_means_only_the_openretro_favorites(self) -> None:
        self.assertEqual(Favorites(str(self.path), []).uuids(), [])
        favorites = Favorites(str(self.path), [ZOOL])
        self.assertEqual(favorites.uuids(), [ZOOL])
        self.assertTrue(favorites.contains(ZOOL))
        self.assertFalse(favorites.contains(SLAM_TILT))
        self.assertFalse(self.path.exists())

    def test_toggle_adds_then_removes_and_saves_each_time(self) -> None:
        favorites = Favorites(str(self.path), [])
        self.assertTrue(favorites.toggle(SLAM_TILT))
        self.assertTrue(favorites.toggle(ZOOL))
        self.assertEqual(self.read(), SLAM_TILT + "\n" + ZOOL + "\n")
        self.assertFalse(favorites.toggle(SLAM_TILT))
        self.assertEqual(self.read(), ZOOL + "\n")
        self.assertFalse(favorites.contains(SLAM_TILT))
        self.assertTrue(favorites.contains(ZOOL))
        self.assertFalse(Path(str(self.path) + ".partial").exists())

    def test_an_openretro_favorite_is_hidden_then_shown_again(self) -> None:
        favorites = Favorites(str(self.path), [ZOOL, PAC_MANIA])
        self.assertFalse(favorites.toggle(ZOOL))
        self.assertEqual(self.read(), "-" + ZOOL + "\n")
        self.assertEqual(favorites.uuids(), [PAC_MANIA])
        self.assertTrue(favorites.toggle(ZOOL))
        self.assertEqual(self.read(), "")
        self.assertEqual(favorites.uuids(), [PAC_MANIA, ZOOL])

    def test_a_game_added_here_then_on_openretro_stays_a_favorite(self) -> None:
        favorites = Favorites(str(self.path), [])
        favorites.toggle(ZOOL)
        favorites.set_remote_uuids([ZOOL])
        self.assertEqual(favorites.uuids(), [ZOOL])
        self.assertFalse(favorites.toggle(ZOOL))
        self.assertEqual(self.read(), "-" + ZOOL + "\n")
        self.assertEqual(favorites.uuids(), [])

    def test_the_file_is_read_back_without_blanks_or_duplicates(self) -> None:
        self.path.write_text(
            ZOOL
            + "\n\n  "
            + SLAM_TILT
            + "  \n"
            + ZOOL
            + "\n- "
            + PAC_MANIA
            + "\n-"
            + PAC_MANIA
            + "\n",
            encoding="UTF-8",
        )
        favorites = Favorites(str(self.path), [PAC_MANIA, NOT_IN_DATABASE])
        self.assertEqual(favorites.uuids(), [ZOOL, SLAM_TILT, NOT_IN_DATABASE])
        self.assertFalse(favorites.contains(PAC_MANIA))


class FavoritesGameListTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        database_path = str(self.root / "Launcher.sqlite")
        get_path = mock.patch.object(Database, "get_path", return_value=database_path)
        get_path.start()
        self.addCleanup(get_path.stop)
        settings = {"database_show_adult": "0", "database_show_unpublished": "0"}
        database_module = sys.modules[Database.__module__]
        app = mock.patch.object(database_module, "app", SimpleNamespace(settings=settings))
        app.start()
        self.addCleanup(app.stop)
        data_dir = mock.patch.object(FSGSDirectories, "get_data_dir", return_value=str(self.root))
        data_dir.start()
        self.addCleanup(data_dir.stop)
        instance = mock.patch.object(Favorites, "_instance", None)
        instance.start()
        self.addCleanup(instance.stop)
        self.database = Database(Database.SENTINEL)
        self.database.init()
        thread_local = mock.patch.object(
            Database, "thread_local", SimpleNamespace(database=self.database)
        )
        thread_local.start()
        self.addCleanup(thread_local.stop)
        cursor = self.database.cursor()
        self.add_game(cursor, PAC_MANIA, "Pac-Mania", have=4)
        self.add_game(cursor, SLAM_TILT, "Slam Tilt", have=4)
        self.add_game(cursor, ZOOL, "Zool", have=0)
        self.add_list(cursor, REMOTE_FAVORITES, Database.FAVORITES_LIST_NAME, [PAC_MANIA])
        self.add_list(cursor, OTHER_LIST, "Pinball", [SLAM_TILT])
        self.database.commit()

    @staticmethod
    def add_game(cursor, uuid: str, name: str, have: int) -> None:
        cursor.execute(
            "INSERT INTO game (uuid, name, platform, sort_key, have, adult, published) "
            "VALUES (?, ?, 'amiga', ?, ?, 0, 1)",
            (uuid, name, name.lower(), have),
        )

    @staticmethod
    def add_list(cursor, uuid: str, name: str, game_uuids: list[str]) -> None:
        cursor.execute("INSERT INTO game_list (uuid, name, sync) VALUES (?, ?, '1')", (uuid, name))
        for game_uuid in game_uuids:
            cursor.execute(
                "INSERT INTO game_list_game (list_uuid, game_uuid) VALUES (?, ?)",
                (uuid, game_uuid),
            )

    def favorite_names(self) -> list[str]:
        games = self.database.find_games_new(list_uuid=Database.GAME_LIST_FAVORITES)
        return [game["name"] for game in games]

    def test_the_list_starts_with_the_openretro_favorites(self) -> None:
        self.assertEqual(self.favorite_names(), ["Pac-Mania"])
        self.assertTrue(Favorites.instance().contains(PAC_MANIA))

    def test_the_list_merges_the_games_added_here(self) -> None:
        for uuid in [ZOOL, SLAM_TILT, NOT_IN_DATABASE]:
            Favorites.instance().toggle(uuid)
        self.assertEqual(self.favorite_names(), ["Pac-Mania", "Slam Tilt", "Zool"])

    def test_an_openretro_favorite_removed_here_is_hidden(self) -> None:
        Favorites.instance().toggle(PAC_MANIA)
        self.assertEqual(self.favorite_names(), [])

    def test_a_list_synchronized_later_is_merged(self) -> None:
        Favorites.instance()
        cursor = self.database.cursor()
        cursor.execute(
            "INSERT INTO game_list_game (list_uuid, game_uuid) VALUES (?, ?)",
            (REMOTE_FAVORITES, SLAM_TILT),
        )
        self.database.commit()
        self.assertEqual(self.favorite_names(), ["Pac-Mania", "Slam Tilt"])

    def test_favorites_is_a_card_of_the_filter_menu(self) -> None:
        path = [MenuItem()]
        categories = MenuItem().generate_category_items(path)
        self.assertEqual(categories[0].title, "Favorites")
        self.assertEqual(
            [game.title for game in MenuItem().generate_game_items(path + categories[:1])],
            ["Pac-Mania"],
        )

    def test_the_list_card_is_for_the_other_lists(self) -> None:
        self.assertEqual([title for title, _ in ListItem.get_game_lists()], ["Pinball"])
        self.assertIn("List", self.category_titles([MenuItem()]))
        self.database.cursor().execute("DELETE FROM game_list WHERE uuid = ?", (OTHER_LIST,))
        self.assertNotIn("List", self.category_titles([MenuItem()]))

    def test_a_list_cannot_be_chosen_inside_a_list(self) -> None:
        titles = self.category_titles([MenuItem(), ListItem.create_favorites_item()])
        self.assertNotIn("Favorites", titles)
        self.assertNotIn("List", titles)
        self.assertIn("Letter", titles)

    @staticmethod
    def category_titles(path) -> list[str]:
        return [item.title for item in MenuItem().generate_category_items(path)]

    def test_other_lists_are_unchanged(self) -> None:
        Favorites.instance().toggle(ZOOL)
        games = self.database.find_games_new(list_uuid=OTHER_LIST)
        self.assertEqual([game["name"] for game in games], ["Slam Tilt"])
        games = self.database.find_games_new(list_uuid=Database.GAME_LIST_GAMES)
        self.assertEqual([game["name"] for game in games], ["Pac-Mania", "Slam Tilt"])


if __name__ == "__main__":
    unittest.main()
