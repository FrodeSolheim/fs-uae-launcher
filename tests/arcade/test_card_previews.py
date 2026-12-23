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

from arcade.glui import imageloader
from arcade.glui.bottombar import COORDS, MAIN_SCREEN_SIZE, get_screen_coords
from arcade.glui.cards import COVER_SIZE
from arcade.glui.items import (
    PREVIEW_GAME_COUNT,
    SCREEN_COUNT,
    GameItem,
    LetterItem,
    MenuItem,
    PlatformItem,
    ShuffleMenuItem,
)
from arcade.glui.texture import Texture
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


def create_game(name, cover=None, title_picture=None, screens=()) -> GameItem:
    screenshots = [*screens, *[None] * (SCREEN_COUNT - len(screens))]
    return GameItem(["uuid-" + name, name, "amiga", 1990, "", cover, title_picture, *screenshots])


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

    def add_game(self, name, platform, terms, title_picture=None, cover=None) -> None:
        cursor = self.database.cursor()
        cursor.execute(
            "INSERT INTO game (uuid, name, platform, sort_key, front_image, title_image, have, "
            "adult, published) VALUES (?, ?, ?, ?, ?, ?, 4, 0, 1)",
            ("uuid-" + name, name, platform, name.lower(), cover, title_picture),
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

    def get_category_screens(self, *games) -> list:
        item = LetterItem("A")
        for game in games:
            game.get_screen_texture = lambda n, game=game: (game.title, n)
        with (
            mock.patch.object(item, "get_preview_games", return_value=games),
            mock.patch.object(Texture, "missing_screenshot", "missing"),
        ):
            return [item.get_screen_texture(n) for n in range(1, 6)]

    def test_the_screenshots_go_through_the_games_in_turn(self) -> None:
        self.assertEqual(
            self.get_category_screens(
                create_game("Agony", screens=["1", "2", "3", "4", "5"]),
                create_game("Apidya", screens=["1", "2", "3", "4", "5"]),
            ),
            [("Agony", 1), ("Apidya", 1), ("Agony", 2), ("Apidya", 2), ("Agony", 3)],
        )

    def test_a_game_without_screenshots_leaves_its_turns_to_the_others(self) -> None:
        self.assertEqual(
            self.get_category_screens(
                create_game("Black Dawn", cover="cover"),
                create_game("Rygar", cover="cover", screens=["1", "2"]),
            ),
            [("Black Dawn", 1), ("Rygar", 1), ("Rygar", 2), ("Rygar", 3), "missing"],
        )

    def test_games_without_a_cover_are_shown_when_no_game_has_one(self) -> None:
        for name, title_picture in [("Quadrel", "sha1:title"), ("Quest", None)]:
            self.add_game(name, "amiga", ["l:q", "s:amiga"], title_picture)
        self.assertEqual(self.names(LetterItem("Q").get_preview_games()), ["Quadrel"])
        self.add_game("Qwak", "amiga", ["l:q", "s:amiga"], cover="sha1:cover")
        self.assertEqual(self.names(LetterItem("Q").get_preview_games()), ["Qwak"])


class GamePicturesTestCase(unittest.TestCase):
    def test_a_card_shows_the_cover_else_the_title_picture_else_a_screenshot(self) -> None:
        size = "?w=480&h=640&t=cc&f=jpg"
        game = create_game("Zool", cover="cover", title_picture="title", screens=["1"])
        self.assertEqual(game.get_image_files(), ["cover" + size])
        game = create_game("Solomon's Key 2", title_picture="title", screens=["1"])
        self.assertEqual(game.get_image_files(), ["title" + size])
        game = create_game("Sqrxz", screens=["1"])
        self.assertEqual(game.get_image_files(), ["1" + size])
        self.assertEqual(create_game("Roll or Die").get_image_files(), [])

    def test_a_card_without_a_cover_nor_a_title_picture_shows_the_title(self) -> None:
        with (
            mock.patch.object(MenuItem, "render"),
            mock.patch("arcade.glui.items.render_card_label") as render_card_label,
        ):
            create_game("Zool", cover="cover").render(0.75, 1.0)
            create_game("Solomon's Key 2", title_picture="title").render(0.75, 1.0)
            render_card_label.assert_not_called()
            create_game("Roll or Die").render(0.75, 1.0)
            render_card_label.assert_called_once_with("Roll or Die", 0.75, 1.0)

    def test_the_title_picture_and_the_cover_stand_in_for_missing_screenshots(self) -> None:
        cover = "cover?w=480&h=640&t=cc&f=jpg"
        game = create_game("Black Dawn", cover="cover")
        self.assertEqual([game.get_screen_path(n) for n in (1, 2)], [cover, None])
        game = create_game("Aliex", cover="cover", title_picture="title", screens=["1", "2"])
        self.assertEqual(game.get_screen_paths(), ["1?s=1x", "2?s=1x", "title?s=1x", cover])
        screens = ["1", "2", "3", "4", "5"]
        game = create_game("Zool", cover="cover", title_picture="title", screens=screens)
        self.assertEqual(game.get_screen_paths(), [screen + "?s=1x" for screen in screens])

    def test_other_pictures_stand_in_for_those_that_cannot_be_loaded(self) -> None:
        size = "?w=480&h=640&t=cc&f=jpg"
        screens = ["1", "2", "3", "4", "5"]
        game = create_game("Extase", cover="cover", title_picture="title", screens=screens)
        with mock.patch.object(imageloader, "error_set", {"cover" + size, "2?s=1x"}):
            self.assertEqual(game.get_image_files(), ["title" + size])
            self.assertEqual(
                game.get_screen_paths(), ["1?s=1x", "3?s=1x", "4?s=1x", "5?s=1x", "title?s=1x"]
            )
        self.assertEqual(game.get_image_files(), ["cover" + size])
        game = create_game("Extase", cover="cover", title_picture="title")
        with mock.patch.object(imageloader, "error_set", {"cover" + size}):
            self.assertEqual(game.get_screen_paths(), ["title?s=1x"])

    def test_the_bottom_bar_shows_the_middle_of_a_cover(self) -> None:
        screenshot = Texture(1, size=(320, 400))
        self.assertEqual(get_screen_coords(screenshot, MAIN_SCREEN_SIZE), COORDS)
        cover = Texture(1, size=COVER_SIZE)
        left, right, bottom, top = get_screen_coords(cover, MAIN_SCREEN_SIZE)
        self.assertEqual((left, right), (0.0, 1.0))
        self.assertAlmostEqual(top, 1.0 - bottom)
        shown_width, shown_height = COVER_SIZE[0], COVER_SIZE[1] * (bottom - top)
        self.assertAlmostEqual(
            shown_width / shown_height, MAIN_SCREEN_SIZE[0] / MAIN_SCREEN_SIZE[1]
        )
