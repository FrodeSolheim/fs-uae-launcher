"""Card previews in FS-UAE Arcade: the covers and screenshots of the games a filter or list
card leads to. Run from the repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from arcade.glui.items import (
    PREVIEW_GAME_COUNT,
    LetterItem,
    MenuItem,
    PlatformItem,
    ShuffleMenuItem,
)
from fsgs.Database import Database

GAMES = [
    ("Agony", True),
    ("Alien Breed", True),
    ("Another World", True),
    ("Apidya", True),
    ("Arkanoid", True),
    ("Armalyte", True),
    ("Atomino", False),
    ("Battle Squadron", True),
    ("Lemmings", True),
    ("Zool", True),
]


class CardPreviewsTestCase(unittest.TestCase):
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
        self.database = Database(Database.SENTINEL)
        self.database.init()
        thread_local = mock.patch.object(
            Database, "thread_local", SimpleNamespace(database=self.database)
        )
        thread_local.start()
        self.addCleanup(thread_local.stop)
        cursor = self.database.cursor()
        for i, (name, has_cover) in enumerate(GAMES):
            front_image = "https://openretro.org/image/{0}".format(i) if has_cover else ""
            cursor.execute(
                "INSERT INTO game (id, uuid, name, platform, sort_key, front_image, have, "
                "adult, published) VALUES (?, ?, ?, 'amiga', ?, ?, 4, 0, 1)",
                (i + 1, "uuid-{0}".format(i), name, name.lower(), front_image),
            )
            for term in ["l:" + name[0].lower(), "s:amiga"]:
                cursor.execute("INSERT INTO search_term (game, term) VALUES (?, ?)", (i + 1, term))
        self.database.commit()

    def add_game(self, name, platform, terms) -> None:
        cursor = self.database.cursor()
        cursor.execute(
            "INSERT INTO game (uuid, name, platform, sort_key, have, adult, published) "
            "VALUES (?, ?, ?, ?, 4, 0, 1)",
            ("uuid-" + name, name, platform, name.lower()),
        )
        game_id = cursor.lastrowid
        for term in terms:
            cursor.execute("INSERT INTO search_term (game, term) VALUES (?, ?)", (game_id, term))
        self.database.commit()

    @staticmethod
    def names(games) -> list[str]:
        return [game.title for game in games]

    @staticmethod
    def categories() -> list[str]:
        return [item.title for item in MenuItem().generate_category_items([MenuItem()])]

    def test_a_letter_shows_a_sample_of_its_games_with_a_cover(self) -> None:
        names = self.names(LetterItem("A").get_preview_games())
        self.assertEqual(len(names), PREVIEW_GAME_COUNT)
        self.assertTrue(all(name.startswith("A") for name in names))
        self.assertNotIn("Atomino", names)
        self.assertEqual(self.names(LetterItem("A").get_preview_games()), names)

    def test_a_card_shows_four_covers_or_one(self) -> None:
        self.assertEqual(len(LetterItem("A").get_preview_cover_games()), 4)
        self.assertEqual(self.names(LetterItem("Z").get_preview_cover_games()), ["Zool"])
        self.assertEqual(LetterItem("Q").get_preview_cover_games(), [])

    def test_the_filter_path_limits_the_preview(self) -> None:
        item = ShuffleMenuItem()
        item.parent_path = [LetterItem("L")]
        self.assertEqual(self.names(item.get_preview_games()), ["Lemmings"])

    def test_a_platform_keeps_its_own_image(self) -> None:
        item = PlatformItem("amiga")
        self.assertEqual(len(item.get_preview_games()), PREVIEW_GAME_COUNT)
        with mock.patch.object(PlatformItem, "get_image_path", return_value="amiga.png"):
            self.assertEqual(item.get_image_files(), ["amiga.png"])

    def test_the_platform_filter_needs_several_platforms(self) -> None:
        self.assertNotIn("Platform", self.categories())
        self.add_game("Microcosm", "cd32", ["l:m", "s:cd32"])
        self.assertIn("Platform", self.categories())

    def test_the_list_filter_needs_a_list(self) -> None:
        self.assertNotIn("List", self.categories())
        self.database.cursor().execute(
            "INSERT INTO game_list (uuid, name) VALUES ('list-uuid', 'Classics')"
        )
        self.assertIn("List", self.categories())

    def test_the_screenshots_go_through_the_games_in_turn(self) -> None:
        item = LetterItem("A")
        games = [mock.Mock(), mock.Mock()]
        for game in games:
            game.get_screen_texture.side_effect = lambda n, game=game: (game, n)
        with mock.patch.object(item, "get_preview_games", return_value=games):
            screens = [item.get_screen_texture(n) for n in range(1, 6)]
        self.assertEqual(
            screens,
            [(games[0], 1), (games[1], 1), (games[0], 2), (games[1], 2), (games[0], 3)],
        )
