import math
import os
import random
from functools import cached_property

from arcade.glui.constants import (
    TOP_ITEM_ARROW,
    TOP_ITEM_LEFT,
)
from arcade.glui.state import State
from arcade.glui.texture import Texture
from arcade.glui.texturemanager import TextureManager
from arcade.resources import gettext, resources
from fsbc.util import memoize
from fsgs.Database import Database

# from numpy import array, float32
from fsgs.platform import PlatformHandler
from fsui.qt import QColor

from .bottombar import FAVORITE_COLOR, FAVORITE_MARK
from .cards import COVER_SIZE, render_card_label, render_card_texture
from .errordialog import show_exception
from .font import BitmapFont
from .imageloader import is_image_missing
from .opengl import fs_emu_blending, fs_emu_texturing
from .render import Render

LIGHTING = False
FAVORITE_LABEL_COLOR = QColor.fromRgbF(*FAVORITE_COLOR)
DIRTY_WHILE_NOT_LOADED = True

PREVIEW_GAME_COUNT = 5
SCREEN_COUNT = 5
EARLIEST_GAME_YEAR = 1950
PREVIEW_MOSAIC_SIZE = 4

GENRES = [
    ("action", "Action"),
    ("actionadventure", "Action Adventure"),
    ("adventure", "Adventure"),
    ("arcade", "Arcade"),
    ("beatemup", "Beat 'em up"),
    ("board", "Board Game"),
    ("breakout", "Breakout"),
    ("cards", "Card Game"),
    ("dungeoncrawler", "Dungeon Crawler"),
    ("educational", "Educational"),
    ("fighting", "Fighting"),
    ("flight", "Flight"),
    ("football", "Football"),
    ("golf", "Golf"),
    ("horror", "Horror"),
    ("manager", "Management"),
    ("maze", "Maze"),
    ("pinball", "Pinball"),
    ("platform", "Platform"),
    ("pointandclick", "Point and Click"),
    ("puzzle", "Puzzle"),
    ("quiz", "Quiz"),
    ("racing", "Racing"),
    ("rpg", "Role-Playing"),
    ("shootemup", "Shoot 'em up"),
    ("shooter", "Shooter"),
    ("simulation", "Simulation"),
    ("sports", "Sports"),
    ("strategy", "Strategy"),
    ("text", "Text Adventure"),
    ("wargame", "Wargame"),
]
PLAYER_COUNTS = [
    ("1", "1 Player"),
    ("2", "2 Players"),
    ("2s", "2 Players at Once"),
    ("3", "3 Players"),
    ("4", "4 Players"),
    ("4s", "4 Players at Once"),
]


def genre_titles(tags):
    return [gettext(title) for tag, title in GENRES if tag in tags]


def create_item_menu(name):
    from arcade.glui.itemmenu import ItemMenu

    return ItemMenu(name)


def create_mesh(width, height, upsidedown):
    hw = width / 2
    hh = height / 2
    if LIGHTING:
        res = 200
        radius = 0.018
    else:
        res = 2
        radius = 0.0
    # radius = 0.1
    mesh = []
    for y in range(0, res + 1):
        y = -hh + y * height / res
        line = []
        mesh.append(line)
        for x in range(0, res + 1):
            x = -hw + x * width / res
            # d = min(x, y, res- x, res -y) / (res / 2.0)
            # rx = x * 2.0 / res
            z = radius
            nx = 0.0
            ny = 0.0
            nz = 1.0
            # edge = False
            # using max to account for rounding errors - d cannot be negative
            d = max(0, hw - abs(x))
            # print(hw, x, d)
            if d < radius:
                d = radius - d
                # d = radius - 1.0 - x
                # print(d, d / radius)
                a = math.acos(d / radius)
                # print(a)
                z = math.sin(a) * radius
                nx = -d if x < 0 else d
                nz = z
                # edge = True
            # using max to account for rounding errors - d cannot be negative
            d = max(0, hh - abs(y))
            if d < radius:
                d = radius - d
                # d = radius - 1.0 - x
                # print(d, d / radius)
                a = math.acos(d / radius)
                # print(a)
                z = min(z, math.sin(a) * radius)
                ny = -d if y < 0 else d
                nz = z
                # edge = True
            nl = math.sqrt(nx**2 + ny**2 + nz**2)
            nx /= nl
            ny /= nl
            nz /= nl
            line.append((x, y, z, nx, ny, nz))
            # if edge:
            #     line.append((x, y, -z, nx, ny, -nz))
    return mesh


# @memoize
# def get_vbo_for_cover(width, height):
#     floats = []
#     upsidedown=False
#     mesh = create_mesh(width, height, upsidedown)
#     hw = width / 2
#     hh = height / 2
#     mesh_size = len(mesh)
#     print(mesh_size)
#     count = 0
#     for iy in range(mesh_size - 1):
#         for ix in range(mesh_size - 1):
#             def vertex(ix, iy):
#                 x, y, z, nx, ny, nz = mesh[iy][ix]
#                 if upsidedown:
#                     s, t = (x + hw) / width, (y + hh) / height
#                 else:
#                     s, t = (x + hw) / width, 1.0 - (y + hh) / height
#                 floats.extend([s, t, nx, ny, nz, x, y, z])
#             vertex(ix, iy)
#             vertex(ix + 1, iy)
#             vertex(ix + 1, iy + 1)
#             vertex(ix, iy + 1)
#             count += 4
#     # FIXME: specify usage with usage kw arg (specify as "static" data,
#     # used often)
#     vbo = VBO(array(floats, dtype=float32))
#     return vbo, count


def render_cover(texture, width, height):
    if not texture:
        texture = Texture.missing_cover
    render_card_texture(texture, -width / 2.0, -0.5, width, height)

    # glPushMatrix()
    # glTranslatef(0.0, height / 2.0 - 0.5, 0.0)
    # vbo, count = get_vbo_for_cover(width, height)
    # vbo.bind()
    # glInterleavedArrays(GL_T2F_N3F_V3F, 0, None)
    # if reflection:
    #     glScalef(1.0, -1.0, 1.0)
    #     glTranslatef(0.0, height, 0.0)
    #     if LIGHTING:
    #         # No point in drawing everything
    #         glDrawArrays(GL_QUADS, 0, count // 4)
    #     else:
    #         glDrawArrays(GL_QUADS, 0, count)
    # else:
    #     glDrawArrays(GL_QUADS, 0, count)
    # vbo.unbind()
    # glPopMatrix()


def render_covers(textures, width, height):
    if len(textures) < PREVIEW_MOSAIC_SIZE:
        render_cover(textures[0] if textures else None, width, height)
        return
    for i, texture in enumerate(textures):
        x = -width / 2.0 + width / 2.0 * (i % 2)
        y = -0.5 + height / 2.0 * (1 - i // 2)
        render_card_texture(texture, x, y, width / 2.0, height / 2.0)


class MenuItem(object):
    def __init__(self, title=""):
        self.ratio = 0.75
        self.title = title
        self.supertitle = ""
        self.subtitle = ""
        self.path_title = title
        self.path_title_active = ""
        # x, y, w and h are used by top menu items
        self.x = 0
        self.y = 0
        self.w = 0
        self.h = 0
        self.enabled = True

    def activate(self, menu):
        print("Activate not overidden")

    @memoize
    def get_image_files(self):
        path = self.get_image_path()
        if path:
            return [path]
        return []

    def get_default_texture(self):
        return Texture.default_item

    def get_texture(self):
        path = self.get_image_path()
        if path:
            try:
                texture = TextureManager.get().get_texture(path)
            except KeyError:
                texture = None
            if texture:
                if texture is Texture.default_item:
                    return Texture.missing_cover
                return texture
            else:
                Render.get().dirty = DIRTY_WHILE_NOT_LOADED
        return Texture.missing_cover
        # return self.get_default_texture()

    @memoize
    def get_image_path(self):
        name = self.get_resource_name()
        if name:
            try:
                return resources.resource_filename(os.path.join("items", name + ".png"))
            except Exception:
                pass
        return None

    def get_resource_name(self):
        return None

    def render(
        self,
        width,
        height,
        border_color=(0.0, 0.0, 0.0, 1.0),
        inner_border_color=(0.92, 0.92, 0.92),
        height_offset=0.0,
        brightness=1.0,
        ratio=None,
        area=None,
    ):
        render_cover(self.get_texture(), width, height)

    def create_menu_path(self, menu):
        path = []
        # while menu:
        if not menu:
            return path
        path.append(menu.selected_item)
        for p in reversed(menu.parents):
            # path.insert(0, menu.selected_item)
            path.insert(0, p.selected_item)
            # menu = menu.parent_menu
        print("create_menu_path", path)
        for p in path:
            print(p.path_title)
        return path

    def get_category_filter(self):
        return None

    def get_game_filter(self):
        return None

    def generate_category_filters(self, menu_path):
        for item in menu_path:
            flt = item.get_category_filter()
            if flt:
                yield flt

    def generate_game_filters(self, menu_path):
        for item in menu_path:
            flt = item.get_game_filter()
            if flt:
                yield flt

    def generate_category_items(self, menu_path):
        category_filters = list(self.generate_category_filters(menu_path))

        def check(cat):
            for flt in category_filters:
                if not flt(cat):
                    return False
            return True

        categories = [
            ListItem.create_favorites_item(),
            PlatformMenuItem(),
            LetterMenuItem(),
            GenreMenuItem(),
            YearMenuItem(),
            PlayersMenuItem(),
            ShuffleMenuItem(),
            ListMenuItem(),
            # KeywordMenuItem(),
        ]
        if len(menu_path) == 0:
            categories.insert(0, AllMenuItem())
        for item in categories:
            item.parent_path = menu_path
        return [item for item in categories if check(item) and item.is_offered()]

    def generate_game_items(self, menu_path):
        args = []
        clause = []
        list_uuid = None
        for item in menu_path:
            c, a = item.get_filter_clause()
            if c:
                clause.append(c)
                args.extend(a)
            if item.get_filter_list_uuid():
                list_uuid = item.get_filter_list_uuid()
        # clause = " ".join(clause)

        filters = list(self.generate_game_filters(menu_path))
        print("filters for", menu_path, "-", filters)
        return self.create_game_items(clause, args, filters, list_uuid)

    @classmethod
    def create_game_items(cls, words, args=None, filters=None, list_uuid=None):
        if filters is None:
            filters = []
        search = " ".join(words)
        item_list = []
        local_game_database = Database.instance()
        for game in local_game_database.find_games_new(
            search=search, database_only=True, list_uuid=list_uuid
        ):
            item = GameItem(game)
            for _filter in filters:
                pass
                # if not filter(game):
                #     break
            else:
                item_list.append(item)
        return item_list

    def get_filter_clause(self):
        return "", []

    def get_filter_list_uuid(self):
        return None

    def update_size_left(self):
        self.update_size(self.get_top_left_text())

    def update_size_right(self):
        self.update_size(self.get_top_right_text())

    def update_size(self, text):
        # w, h = Render.get().measure_text(text, Font.main_path_font)
        w, h = BitmapFont.title_font.measure(text)
        self.w = w + 20 + 20

    def get_top_left_text(self):
        return self.path_title_active.upper() or self.path_title.upper()

    def get_top_right_text(self):
        return self.title.upper()

    def render_top_background(
        self,
        selected,
        style=TOP_ITEM_ARROW,
        mouse_state=False,
        mouse_pressed_state=False,
    ):
        x, y, w, h = self.x, self.y, self.w, self.h
        z = -0.01 - 0.01 * x / 1920
        selected = selected or mouse_state
        if selected:
            fs_emu_texturing(True)
            fs_emu_blending(True)
            if mouse_pressed_state:
                alpha = 0.75
            else:
                alpha = 1.0
            Texture.top_item_background.render(x, y, w, h, z, opacity=alpha)
            # fs_emu_texturing(False)
            # fs_emu_blending(False)
            # gl.glBegin(gl.GL_QUADS)
            # gl.glColor3f(0.00, 0x99 / 0xff, 0xcc / 0xff)
            # gl.glVertex3f(x + 4, y + 4, z)
            # gl.glVertex3f(x + w - 4, y + 4, z)
            # gl.glVertex3f(x + w - 4, y + h - 4, z)
            # gl.glVertex3f(x + 4, y + h - 4, z)
            # gl.glEnd()

            # fs_emu_blending(True)
            # glColor3f(1.0, 1.0, 1.0)
            #
            # #z = -0.01
            #
            # if style == TOP_ITEM_LEFT:
            #     if selected:
            #         texture = Texture.top_item_left_selected
            #     else:
            #         texture = Texture.top_item_left
            #     texture.bind()
            #     tw, th = texture.size
            #     w = 60
            #
            #     glBegin(GL_QUADS)
            #     glTexCoord2f(0.0, 1.0)
            #     glVertex3f(x, y, z)
            #     glTexCoord2f(1.0, 1.0)
            #     glVertex3f(x + w, y, z)
            #     glTexCoord2f(1.0, 0.0)
            #     glVertex3f(x + w, y + h, z)
            #     glTexCoord2f(0.0, 0.0)
            #     glVertex3f(x, y + h, z)
            #     glEnd()
            #     x += 60
            #
            # w = self.w - 60
            #
            # if selected:
            #     texture = Texture.top_item_selected
            #     x = x - 60
            #     w = w + 60
            # else:
            #     texture = Texture.top_item
            # texture.bind()
            # tw, th = texture.size
            # glBegin(GL_QUADS)
            # glTexCoord2f(0.0, 1.0)
            # glVertex3f(x, y, z)
            # glTexCoord2f(1.0, 1.0)
            # glVertex3f(x + w, y, z)
            # glTexCoord2f(1.0, 0.0)
            # glVertex3f(x + w, y + h, z)
            # glTexCoord2f(0.0, 0.0)
            # glVertex3f(x, y + h, z)
            # glEnd()
            #
            # if style == TOP_ITEM_ARROW or style == TOP_ITEM_RIGHT:
            #     if style == TOP_ITEM_ARROW:
            #         if selected:
            #             texture = Texture.top_item_arrow_selected
            #         else:
            #             texture = Texture.top_item_arrow
            #         texture.bind()
            #         tw, th = texture.size
            #     else:
            #         Texture.top_item_right.bind()
            #         tw, th = Texture.top_item_right.size
            #     x = x + w
            #     w = 60
            #
            #     glBegin(GL_QUADS)
            #     glTexCoord2f(0.0, 1.0)
            #     glVertex3f(x, y, z)
            #     glTexCoord2f(1.0, 1.0)
            #     glVertex3f(x + w, y, z)
            #     glTexCoord2f(1.0, 0.0)
            #     glVertex3f(x + w, y + h, z)
            #     glTexCoord2f(0.0, 0.0)
            #     glVertex3f(x, y + h, z)
            #     glEnd()
            #
            # fs_emu_blending(False)

    def render_top_left(self, selected=False):
        state = State.get()
        mouse_state = state.mouse_item == self
        mouse_pressed_state = mouse_state and state.mouse_press_item == self
        self.render_top_background(
            selected,
            style=TOP_ITEM_LEFT,
            mouse_state=mouse_state,
            mouse_pressed_state=mouse_pressed_state,
        )
        text = self.get_top_left_text()
        self.render_top(text, selected)

    def render_top_right(self, selected=False):
        state = State.get()
        mouse_state = state.mouse_item == self
        mouse_pressed_state = mouse_state and state.mouse_press_item == self
        self.render_top_background(
            selected,
            style=TOP_ITEM_LEFT,
            mouse_state=mouse_state,
            mouse_pressed_state=mouse_pressed_state,
        )
        self.render_top(self.get_top_right_text(), selected)

    def render_top(self, text="", selected=False, right_align=False):
        if right_align:
            tw, th = BitmapFont.title_font.measure(text)
            x = self.x + self.w - 20 - tw
        else:
            x = self.x + 20
            # if selected:
            #     color = (0.0, 0.0, 0.0)
            # else:
            #     color = (0.85, 0.85, 0.85)
            # tw, th = Render.get().text(text, Font.main_path_font,
            #         x, self.y + 30, h=TOP_HEIGHT_VISIBLE, color=color)
        BitmapFont.title_font.render(text, x, self.y + 14)
        # print(BitmappedFont.title_font.h)

    def get_screen_texture(self, n):
        return Texture.missing_screenshot
        # return None


class CategoryItem(MenuItem):
    """A filter or one of its choices: the card shows covers of the games it leads to, under
    its title, and the bottom bar shows their screenshots."""

    def __init__(self):
        MenuItem.__init__(self)
        self.parent_path = []
        self._preview_games = None

    def is_offered(self):
        return True

    def find_games(self):
        return self.generate_game_items(self.parent_path + [self])

    def get_preview_games(self):
        if self._preview_games is None:
            games = [game for game in self.find_games() if game.has_picture()]
            games = [game for game in games if game.has_cover()] or games
            if len(games) > PREVIEW_GAME_COUNT:
                games = self.choose_preview_games(games)
            self._preview_games = games
        return self._preview_games

    def choose_preview_games(self, games):
        return random.Random(self.title).sample(games, PREVIEW_GAME_COUNT)

    def get_preview_cover_games(self):
        games = self.get_preview_games()
        if len(games) >= PREVIEW_MOSAIC_SIZE:
            return games[:PREVIEW_MOSAIC_SIZE]
        return games[:1]

    def get_image_files(self):
        return [path for game in self.get_preview_cover_games() for path in game.get_image_files()]

    def render(self, width, height, *args, **kwargs):
        textures = [game.get_texture() for game in self.get_preview_cover_games()]
        render_covers(textures, width, height)
        self.render_label(width, height)

    def render_label(self, width, height):
        render_card_label(self.title, width, height)

    def get_preview_screens(self):
        """The games' pictures in turn: the first one of each game, then the second ones..."""
        games = self.get_preview_games()
        return [
            (game, n)
            for n in range(1, SCREEN_COUNT + 1)
            for game in games
            if n <= len(game.get_screen_paths())
        ]

    def get_screen_texture(self, n):
        screens = self.get_preview_screens()
        if n > len(screens):
            return MenuItem.get_screen_texture(self, n)
        game, game_screen = screens[n - 1]
        return game.get_screen_texture(game_screen)


class AutoExpandItem(CategoryItem):
    def activate(self, menu):
        new_menu = create_item_menu(self.title)
        menu_path = self.create_menu_path(menu)
        new_menu.update_path(menu_path)
        want_selected = len(new_menu)
        for item in self.generate_game_items(menu_path):
            new_menu.append(item)
        if len(new_menu) > want_selected:
            new_menu.set_selected_index(want_selected, immediate=True)
        new_menu.add_add_item()
        return new_menu


class DummyItem(MenuItem):
    def __init__(self, title):
        MenuItem.__init__(self)
        self.title = title


class NoItem(MenuItem):
    def __init__(self, title="N/A"):
        MenuItem.__init__(self)
        self.title = title

    def get_default_texture(self):
        return Texture.missing_cover

    def activate(self, menu):
        return


class NoLastPlayedItem(MenuItem):
    def __init__(self):
        MenuItem.__init__(self)
        self.title = gettext("No Last Played")


class ListMenuItem(CategoryItem):
    def __init__(self):
        CategoryItem.__init__(self)
        self.title = gettext("List")
        self.path_title_active = "Choose List"

    def is_offered(self):
        return bool(ListItem.get_game_lists())

    def activate(self, menu):
        print("ListMenuItem.activate")
        new_menu = create_item_menu(gettext("Select List"))
        menu_path = self.create_menu_path(menu)
        new_menu.update_path(menu_path)
        # Database.cursor.execute("SELECT DISTINCT platform FROM Game "
        #         "ORDER BY platform")
        # items = []
        # for row in Database.cursor:
        #     item = PlatformItem(row[0])
        #     items.append((item.sort_title, item))
        # for sort_title, item in sorted(items):
        #    new_menu.append(item)

        for title, path in ListItem.get_game_lists():
            item = ListItem(title, path)
            item.parent_path = menu_path
            new_menu.append(item)
        return new_menu


class ListItem(AutoExpandItem):
    def __init__(self, title, path):
        AutoExpandItem.__init__(self)
        self.list_path = path
        self.title = title
        # self.platform = platform
        self.path_title = title
        self.subtitle = ""
        self.sort_title = self.title
        # self.game_filter_set = set()
        self._list = None

    def render_label(self, width, height):
        if self.list_path == Database.GAME_LIST_FAVORITES:
            render_card_label(f"{FAVORITE_MARK} {self.title}", width, height, FAVORITE_LABEL_COLOR)
        else:
            AutoExpandItem.render_label(self, width, height)

    @classmethod
    def create_favorites_item(cls):
        return cls(gettext("Favorites"), Database.GAME_LIST_FAVORITES)

    @classmethod
    def get_game_lists(cls):
        """The lists other than Favorites, which has its own card."""
        result = []
        local_game_database = Database.instance()
        for list_uuid, list_name in local_game_database.get_game_lists():
            if list_name != Database.FAVORITES_LIST_NAME:
                result.append((list_name, list_uuid))
        return result

    def get_category_filter(self):
        def category_filter(category):
            if category.__class__ in [ListMenuItem, ListItem]:
                return False
            return True

        return category_filter

    def get_filter_list_uuid(self):
        return self.list_path

        # @memoize

    # def get_list_contents(self):
    #     if self._list is None:
    #         self._list = set()
    #         local_game_database = Database.instance()
    #         local_game_database.get
    #     return self._list

    # def get_game_filter(self):
    #
    #     def game_filter(game):
    #         game_uuids = set()
    #         if game.uuid in game_uuids:
    #             return True
    #         return False
    #
    #     return game_filter

    # def get_filter_clause(self):
    #     # FIXME: NUMBERS
    #     return "AND platform = ?", [self._platform]
    #     print(name)


class PlatformMenuItem(CategoryItem):
    def __init__(self):
        CategoryItem.__init__(self)
        self.title = gettext("Platform")
        self.path_title_active = "Choose Platform"

    def is_offered(self):
        return len(self.find_platforms()) > 1

    def find_platforms(self):
        return {game.platform for game in self.find_games() if game.platform}

    def activate(self, menu):
        print("PlatformMenuItem.activate")
        new_menu = create_item_menu(gettext("Select Platform"))
        menu_path = self.create_menu_path(menu)
        new_menu.update_path(menu_path)
        items = [PlatformItem(platform) for platform in self.find_platforms()]
        for item in sorted(items, key=lambda item: item.sort_title):
            item.parent_path = menu_path
            new_menu.append(item)
        return new_menu


class PlatformItem(AutoExpandItem):
    def __init__(self, platform):
        AutoExpandItem.__init__(self)
        self._platform = platform
        # using self.platform for "description"

        # self.sort_title = ""
        # try:
        #    self.title, self.subtitle, self.sort_title = {
        #        "Amiga": (
        #            "Amiga",
        #            "Commodore Amiga",
        #            "Commodore 2"),
        #        "amstrad-cpc": (
        #            "Amstrad CPC",
        #            "Color Personal Computer",
        #            ""),
        #        "apple-II": (
        #            "Apple II",
        #            "II/Plus/e/c",
        #            ""),
        #        "arcade": (
        #            "Arcade Video Games",
        #            "Multiple Arcade Machines",
        #            ""),
        #        "atari-2600": (
        #            "Atari 2600",
        #            "Video Computer System",
        #            "Atari 1"),
        #        "atari-8-bit": (
        #            "Atari 8-Bit",
        #            "Atari 400/800/XL/XE",
        #            "Atari 2"),
        #        "atari-5200": (
        #            "Atari 5200",
        #            "Atari 5200 SuperSystem",
        #            "Atari 3"),
        #        "atari-7800": (
        #            "Atari 7800",
        #            "Atari 7800 ProSystem",
        #            "Atari 4"),
        #        "atari-st": (
        #            "Atari ST",
        #            "Atari ST/STE",
        #            "Atari 5"),
        #        "bbc-micro": (
        #            "BBC Micro",
        #            "Acorn BCC Micro",
        #            ""),
        #        "commodore-64": (
        #            "Commodore 64",
        #            "",
        #            "Commodore 1"),
        #        "game-boy": (
        #            "Game Boy",
        #            "",
        #            "Nintendo 2"),
        #        "game-boy-color": (
        #            "Game Boy Color",
        #            "",
        #            "Nintendo 5"),
        #        "game-boy-advance": (
        #            "Game Boy Advance",
        #            "",
        #            "Nintendo 6"),
        #        "game-cube": (
        #            "GameCube",
        #            "Nintendo GameCube",
        #            "Nintendo 7"),
        #        "game-gear": (
        #            "Game Gear",
        #            "Sega Game Gear",
        #            "Sega 3"),
        #        "lynx": (
        #            "Atari Lynx",
        #            "",
        #            "Atari 6"),
        #        "nintendo": (
        #            "Nintendo",
        #            "",
        #            "Nintendo 1"),
        #        "nintendo-64": (
        #            "Nintendo 64",
        #            "",
        #            "Nintendo 4"),
        #        "DOS": (
        #            "DOS",
        #            "IBM PC Compatible",
        #            "PC 1"),
        #        "master-system": (
        #            "Master System",
        #            "Sega Master System / Mark III",
        #            "Sega 1"),
        #        "mega-drive": (
        #            "Mega Drive",
        #            "Sega Mega Drive / Genesis",
        #            "Sega 2"),
        #        "playstation": (
        #            "PlayStation",
        #            "Sony PlayStation",
        #            ""),
        #        "playstation-2": (
        #            "PlayStation 2",
        #            "Sony PlayStation 2",
        #            ""),
        #        "super-nintendo": (
        #            "Super Nintendo",
        #            "Entertainment System",
        #            "Nintendo 3"),
        #        "turbografx-16": (
        #            "TurboGrafx-16",
        #            "Entertainment SuperSystem",
        #            ""),
        #        "wii": (
        #            "Wii",
        #            "Nintendo Wii",
        #            "Nintendo 8"),
        #        "windows": (
        #            "Windows",
        #            "IBM PC Compatible",
        #            "PC 2"),
        #        "zx-spectrum": (
        #            "ZX Spectrum",
        #            "Sinclair ZX Spectrum",
        #            ""),
        #    }[platform]
        # except KeyError:
        #    self.title = platform
        self.platform = platform
        self.path_title = platform

        self.title = PlatformHandler.get_platform_name(platform)
        self.path_title = self.title

        # self.title = ""
        # self.title = "CHOOSE PLATFORM: " + self.title
        # self.subtitle = ""
        self.subtitle = "CHOOSE PLATFORM"

        # if not self.sort_title:
        #     self.sort_title = self.title

        # FIXME: for now, test using just title as sort title
        self.sort_title = self.title

    def get_category_filter(self):
        def category_filter(category):
            if category.__class__ == PlatformMenuItem:
                return False
            return True

        return category_filter

    # def get_game_filter(self):
    #     def game_filter(game_info):
    #         if game_info.platform == self._platform:
    #             return True
    #         return False
    #     return game_filter

    def get_image_files(self):
        return MenuItem.get_image_files(self) or CategoryItem.get_image_files(self)

    def render(self, width, height, *args, **kwargs):
        if self.get_image_path():
            MenuItem.render(self, width, height, *args, **kwargs)
        else:
            CategoryItem.render(self, width, height, *args, **kwargs)

    @memoize
    def get_resource_name(self):
        name = ""
        for c in self._platform.lower():
            if c in "abcdefghijklmnopqrstuvwxyz0123456789":
                name = name + c
        return name

    def get_filter_clause(self):
        return "s:{0}".format(self._platform), []


class AllMenuItem(AutoExpandItem):
    def __init__(self):
        AutoExpandItem.__init__(self)
        self.title = gettext("All")
        self.path_title = "All Games"

    def get_category_filter(self):
        def category_filter(category):
            return False

        return category_filter

        # def get_game_filter(self):
        #     def game_filter(game_info):
        #         return True
        #     return game_filter


class ShuffleMenuItem(CategoryItem):
    def __init__(self):
        CategoryItem.__init__(self)
        self.title = gettext("Shuffle")
        self.path_title = "Shuffle"
        # FIXME: Sort game list in random order

    def choose_preview_games(self, games):
        return random.sample(games, PREVIEW_GAME_COUNT)

    def activate(self, menu):
        new_menu = create_item_menu(self.title)
        menu_path = self.create_menu_path(menu)
        new_menu.update_path(menu_path)
        game_items = list(self.generate_game_items(menu_path))
        random.shuffle(game_items)
        for item in game_items:
            new_menu.append(item)
        return new_menu


class LetterMenuItem(CategoryItem):
    def __init__(self):
        CategoryItem.__init__(self)
        self.title = gettext("Letter")
        self.path_title_active = "Choose Letter"

    def activate(self, menu):
        print("LetterMenuItem.activate")
        new_menu = create_item_menu(gettext("Select First Letter"))
        menu_path = self.create_menu_path(menu)
        new_menu.update_path(menu_path)
        for letter in "#ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            item = LetterItem(letter)
            item.parent_path = menu_path
            if item.find_games():
                new_menu.append(item)
        return new_menu


class LetterItem(AutoExpandItem):
    def __init__(self, letter):
        AutoExpandItem.__init__(self)
        self.letter = letter
        self.title = letter
        self.path_title = letter

    def get_category_filter(self):
        def category_filter(category):
            if category.__class__ == LetterMenuItem:
                return False
            return True

        return category_filter

    # def get_game_filter(self):
    #     def game_filter(game_info):
    #         if game_info.sort_title[0] == self.letter:
    #             return True
    #         if self.letter == "#":
    #             if game_info.sort_title[0] in "0123456789":
    #                 return True
    #         return False
    #     return game_filter

    def get_filter_clause(self):
        # FIXME: NUMBERS
        # if self.letter == "#":
        #     clause = ["AND (0 = 1"]
        #     params = []
        #     for c in "0123456789":
        #         clause.append(" OR name LIKE ?")
        #         params.append("{0}%".format(c))
        #     clause.append(")")
        #     return "".join(clause), params
        # return "AND name LIKE ?", ["{0}%".format(self.letter)]
        return "l:{0}".format(self.letter.lower()), []


class FilterMenuItem(CategoryItem):
    """A filter that offers only the choices that have games among those shown, and that is left
    out when there are none."""

    menu_title = ""

    def create_choices(self, menu_path):
        raise NotImplementedError

    def find_choices(self, menu_path):
        for item in self.create_choices(menu_path):
            item.parent_path = menu_path
            if item.find_games():
                yield item

    def is_offered(self):
        return next(self.find_choices(self.parent_path + [self]), None) is not None

    def activate(self, menu):
        new_menu = create_item_menu(self.menu_title)
        menu_path = self.create_menu_path(menu)
        new_menu.update_path(menu_path)
        for item in self.find_choices(menu_path):
            new_menu.append(item)
        return new_menu


class GenreMenuItem(FilterMenuItem):
    def __init__(self):
        FilterMenuItem.__init__(self)
        self.title = gettext("Genre")
        self.path_title_active = "Choose Genre"
        self.menu_title = gettext("Select Genre")

    def create_choices(self, menu_path):
        items = [GenreItem(tag, gettext(title)) for tag, title in GENRES]
        return sorted(items, key=lambda item: item.title)


class GenreItem(AutoExpandItem):
    def __init__(self, tag, title):
        AutoExpandItem.__init__(self)
        self.tag = tag
        self.title = title
        self.path_title = title

    def get_category_filter(self):
        def category_filter(category):
            return category.__class__ != GenreMenuItem

        return category_filter

    def get_filter_clause(self):
        return "tag:{0}".format(self.tag), []


class YearMenuItem(FilterMenuItem):
    def __init__(self):
        FilterMenuItem.__init__(self)
        self.title = gettext("Year")
        self.path_title_active = "Choose Year"
        self.menu_title = gettext("Select Year")

    def create_choices(self, menu_path):
        years = {game.year for game in self.generate_game_items(menu_path)}
        return [YearItem(year) for year in sorted(y for y in years if isinstance(y, int))]


class YearItem(AutoExpandItem):
    def __init__(self, year):
        AutoExpandItem.__init__(self)
        self._year = year
        self.title = str(year)
        self.path_title = str(year)

    def get_filter_clause(self):
        return "year:{0}".format(self._year), []

    def get_category_filter(self):
        def category_filter(category):
            if category.__class__ == YearMenuItem:
                return False
            return True

        return category_filter

        # def get_game_filter(self):
        #     def game_filter(game_info):
        #         if game_info.year == self._year:
        #             return True
        #         return False
        #     return game_filter


class PlayersMenuItem(FilterMenuItem):
    def __init__(self):
        FilterMenuItem.__init__(self)
        self.title = gettext("Players")
        self.path_title_active = "Choose Players"
        self.menu_title = gettext("Select Players")

    def create_choices(self, menu_path):
        return [PlayersItem(players, gettext(title)) for players, title in PLAYER_COUNTS]


class PlayersItem(AutoExpandItem):
    def __init__(self, players, title):
        AutoExpandItem.__init__(self)
        self.players = players
        self.title = title
        self.path_title = title

    def get_category_filter(self):
        def category_filter(category):
            return category.__class__ != PlayersMenuItem

        return category_filter

    def get_filter_clause(self):
        return "players:{0}".format(self.players), []


class KeywordMenuItem(MenuItem):
    def __init__(self):
        MenuItem.__init__(self)
        self.title = gettext("Keyword")
        self.path_title_active = "Choose Keyword"

    def activate(self, menu):
        print("KeywordMenuItem.activate")
        new_menu = create_item_menu(gettext("Select Keyword"))
        menu_path = self.create_menu_path(menu)
        new_menu.update_path(menu_path)
        category_filters = list(self.generate_category_filters(menu_path))

        def check(cat):
            for flt in category_filters:
                if not flt(cat):
                    return False
            return True

        # for keyword in GameList().get().get_keywords():
        #     item = KeywordItem(keyword)
        #     if check(item):
        #         new_menu.append(item)
        return new_menu


class KeywordItem(AutoExpandItem):
    def __init__(self, keyword):
        AutoExpandItem.__init__(self)
        self.keyword = keyword
        self.title = keyword
        self.path_title = keyword

    def get_category_filter(self):
        def category_filter(category):
            if category.__class__ == KeywordItem:
                if category.keyword == self.keyword:
                    return False
            return True

        return category_filter

        # def get_game_filter(self):
        #     def game_filter(game_info):
        #         if self.keyword in game_info.keywords:
        #             return True
        #         return False
        #     return game_filter


def get_card_image_path(picture):
    return picture + "?w={}&h={}&t=cc&f=jpg".format(*COVER_SIZE)


class GameItem(MenuItem):
    def __init__(self, game_info):
        MenuItem.__init__(self)
        self.game_info = game_info
        # self.id = id
        self.uuid = game_info[0]
        self.title = game_info[1]

        # id, name, configurations, platform, ratio=0.75,
        #     screenratio=1.33, year="", publisher="", developer="",
        #     subtitlepos=-1

        # when a game item is the selected item in the parent menu,
        # we are displaying category items
        self.path_title_active = "Add Filter"

        # self.name = name
        self.configurations = []
        # self.platform = platform
        # print("self.platform = ", self.platform)
        # self.title = name
        # FIXME: Get correct year
        # self.year = year
        # self.publisher = publisher
        # self.developer = developer
        self.subtitle = ""

        ratio = 0.75
        screenratio = 1.33

        if ratio:
            self.ratio = ratio
        else:
            # if self.platform == "Game Boy":
            #     self.ratio = 1.0
            # elif self.platform == "Game Boy Color":
            #     self.ratio = 1.0
            # elif self.platform == "Game Boy Advance":
            #     self.ratio = 1.0
            # elif self.platform == "Super Nintendo":
            #     self.ratio = 1.33
            # elif self.platform == "Nintendo 64":
            #     self.ratio = 1.33
            # else:
            #     self.ratio = 0.75
            self.ratio = 0.75
        self.screenratio = screenratio or 1.33

        # FIXME: REMOVE
        self.ratio = 0.75

        # if subtitlepos > 0:
        #     self.title = name[:subtitlepos].strip()
        #     self.subtitle = name[subtitlepos:].strip()
        # elif subtitlepos < 0:
        #     self.supertitle = name[:-subtitlepos].strip()
        #     self.title = name[-subtitlepos:].strip()
        # else:
        #     self.fix_titles()

    @property
    def name(self):
        return self.game_info[1]

    # @property
    # def title(self):
    #     return self.game_info[1]

    @property
    def platform(self):
        return self.game_info[2]

    @property
    def year(self):
        year = self.game_info[3]
        if isinstance(year, int) and year < EARLIEST_GAME_YEAR:
            return None
        return year

    @property
    def publisher(self):
        return self.game_info[4]

    @cached_property
    def genres(self):
        return genre_titles(Database.instance().get_game_tags(self.uuid))

    def fix_titles(self):
        try:
            title, subtitle = self.title.split(":", 1)
        except ValueError:
            pass
        else:
            # if len(title) >= 8:
            self.title = title
            self.subtitle = subtitle
        if not self.subtitle:
            if "(" in self.title:
                if self.title[-1] == ")":
                    pos = self.title.index("(")
                    self.subtitle = self.title[pos + 1 : -1].strip()
                    self.title = self.title[:pos].strip()
        # if not self.subtitle:
        #     if len(self.title) > 30 and " in " in self.title:
        #         pos = self.title.find(" in ")
        #         if pos > 8:
        #             self.subtitle = self.title[pos+4:].strip()
        #             self.title = self.title[:pos+4].strip()
        #             self.subtitle = self.subtitle[0].upper() +
        # self.subtitle[1:]
        if not self.subtitle:
            try:
                title, subtitle = self.title.split(" - ", 1)
            except ValueError:
                pass
            else:
                if len(title) >= 8:
                    self.title = title
                    self.subtitle = subtitle
        if not self.subtitle:
            pos = self.title.find(" and the ")
            if pos > 7:
                self.subtitle = self.title[pos:].strip()
                self.title = self.title[:pos].strip()
                # self.subtitle = self.subtitle[0].upper() + self.subtitle[1:]

    def activate(self, menu):
        try:
            from arcade.glui.gamemenu import GameMenu

            new_menu = GameMenu(self)
        except Exception:
            show_exception()
            print("returning None")
            return None
        return new_menu

    def get_default_texture(self):
        return Texture.missing_cover

    @property
    def cover(self):
        return self.game_info[5]

    @property
    def title_picture(self):
        return self.game_info[6]

    @property
    def screenshots(self):
        return [screenshot for screenshot in self.game_info[7 : 7 + SCREEN_COUNT] if screenshot]

    def has_cover(self):
        return bool(self.cover)

    def has_picture(self):
        return bool(self.cover or self.title_picture or self.screenshots)

    def render(self, width, height, *args, **kwargs):
        MenuItem.render(self, width, height, *args, **kwargs)
        if not self.cover and not self.title_picture:
            render_card_label(self.title, width, height)

    def get_image_path(self):
        # FIXME: FIXME: DISABLED TEMPORARILY
        # FIXME: USING 512-size only for now

        # if False and os.path.exists("../fs-game-database/game/texture"):
        # if os.path.exists("../fs-game-database/game/texture"):
        #     base_path = "../fs-game-database/game/texture"
        #     path = os.path.join(base_path, NameUtil.create_cmpname(
        #             self.platform), cmp_name, "front-512.jpg")
        #             #self.platform), cmp_name, "front-1024.jpg")
        #     if os.path.exists(path):
        #         return path
        # #else:
        # base_path = os.path.join(pyapp.app.get_data_dir(), "texture")
        # if os.path.exists("c:\\data\\game\\info"):
        #     base_path = "c:\\data\\game\\info"
        # else:
        #     base_path = os.path.join(pyapp.app.get_data_dir(), "info")
        # base_path = os.path.join(GameCenter.data_dir, "info")
        # path = os.path.join(base_path, NameUtil.create_cmpname(self.platform),
        #         cmp_name, "front.jpg")
        # if not os.path.exists(path):
        #     base_path = "c:\\data\\game\\info"
        #     path = os.path.join(base_path, NameUtil.create_cmpname(
        #             self.platform), cmp_name, "front.jpg")
        #         #cmp_name, "front-1024.jpg")
        # if not os.path.exists(path):
        #     path = os.path.join(base_path,
        #             NameUtil.create_cmpname(self.platform),
        #             cmp_name, "front-512.jpg")
        # path = os.path.join(NameUtil.create_cmpname(self.platform),
        #         cmp_name, "front.jpg")
        # return path
        # return self.game_info[5] + "?s=512&t=jpg"
        for picture in [self.cover, self.title_picture, *self.screenshots]:
            if picture:
                path = get_card_image_path(picture)
                if not is_image_missing(path):
                    return path
        return None

    # @memoize
    # def get_image_files(self):
    #     path = self.get_image_path()
    #     if os.path.exists(path):
    #         return [path]
    #     return []

    def get_image_files(self):
        path = self.get_image_path()
        # if path and os.path.exists(path):
        if path:
            return [path]
        return []

    def get_screen_paths(self):
        """The screenshots, then the title picture and the cover if some screenshots are missing."""
        paths = [
            picture + "?s=1x" for picture in [*self.screenshots, self.title_picture] if picture
        ]
        if self.has_cover():
            paths.append(get_card_image_path(self.cover))
        return [path for path in paths if not is_image_missing(path)][:SCREEN_COUNT]

    def get_screen_path(self, n):
        paths = self.get_screen_paths()
        if n > len(paths):
            return None
        return paths[n - 1]

    def get_screen_texture(self, n):
        path = self.get_screen_path(n)
        # print("get_screen_texture", repr(path))

        if path:
            # FIXME: LOAD WITH THE REST OF THE COVERS!
            TextureManager.get().load_images([path])
            try:
                texture = TextureManager.get().get_texture(path)
            except KeyError:
                texture = None
            if not texture:
                Render.get().dirty = DIRTY_WHILE_NOT_LOADED
            if texture is Texture.default_item:
                return Texture.missing_screenshot
            return texture
        return Texture.missing_screenshot
