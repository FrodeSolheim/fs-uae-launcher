"""FS-UAE Arcade's mouse support, without a window. Run from the repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import math
import unittest
from types import SimpleNamespace
from unittest import mock

import arcade.glui.menu
from arcade.glui import window
from arcade.glui.gamemenu import SIDEBAR_LEFT, GameConfigList, GameInfoPanel, GameMenu
from arcade.glui.inputmenu import InputMenu
from arcade.glui.itemmenu import get_item_position, get_item_size
from arcade.glui.items import MenuItem
from arcade.glui.render import Render
from arcade.glui.state import State

CENTER = (960, 700)
RIGHT = (1300, 700)
LEFT = (620, 700)
FLOOR = (960, 60)
ADD_ITEM = (440, 1050)
TITLE = (100, 1050)
CONFIGURATIONS = [(str(i), "Variant " + str(i), "", 4) for i in range(3)]


class Item(MenuItem):
    def __init__(self, title, result=None):
        super().__init__(title)
        self.result = result
        self.activations = 0

    def activate(self, menu):
        self.activations += 1
        return self.result


def project(distance, x, y):
    """Where the point (x, y) of a card is drawn, in the 1920x1080 coordinate system."""
    position, rotation = get_item_position(distance)
    angle = math.radians(rotation)
    view_x = position[0] + math.cos(angle) * x
    view_y = position[1] + y
    view_z = position[2] - math.sin(angle) * x
    focal_length = 1 / math.tan(math.radians(45 / 2))
    return (
        (view_x * focal_length / (16 / 9) / -view_z + 1) * 960,
        (view_y * focal_length / -view_z + 1) * 540,
    )


class MouseTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.patch(Render, "_instance", new=None)
        self.patch(window, "current_menu", new=None)
        self.patch(window, "set_items_brightness")
        settings = {"game-center:top-logo": "0", "game-center:top-clock": "0"}
        for module in [arcade.glui.menu, arcade.glui.topmenu]:
            self.patch(module, "app", new=SimpleNamespace(settings=settings))
        self.state = State.get()
        self.state.time = 0

    def patch(self, target, name, **kwargs) -> None:
        patcher = mock.patch.object(target, name, **kwargs)
        patcher.start()
        self.addCleanup(patcher.stop)

    def show_items(self, count):
        menu = window.ItemMenu()
        for i in range(count):
            menu.append(Item(str(i)))
        self.state.history = [menu]
        window.set_current_menu(menu)
        return menu

    @staticmethod
    def send(type_, pos=(960, 540), **values) -> None:
        window.handle_mouse_event({"type": "mouse-" + type_, "pos": pos, **values})

    def click(self, pos, release_pos=None, button="left") -> None:
        self.send("press", pos, button=button)
        self.send("release", release_pos or pos, button=button)

    def test_a_card_is_found_where_it_is_drawn(self) -> None:
        menu = self.show_items(20)
        menu.set_selected_index(10, immediate=True)
        width, height = get_item_size(menu[10])
        for index in [10, 11, 9]:
            outer = 0.45 * width * (-1 if index < 10 else 1)
            for y in [-0.45, height - 0.55]:
                pos = project(index - 10, outer, y)
                self.assertEqual(menu.find_mouse_target(pos), index)
        for index in [12, 15, 8, 5]:
            pos = project(index - 10, 0.49 * width * (-1 if index < 10 else 1), 0.2)
            self.assertEqual(menu.find_mouse_target(pos), index)
        self.assertIsNone(menu.find_mouse_target(project(0, 0, -0.55)))
        self.assertIsNone(menu.find_mouse_target(project(0, 0, height - 0.45)))

    def test_only_the_cards_that_are_shown_are_found(self) -> None:
        menu = self.show_items(2)
        self.assertEqual(menu.find_mouse_target(RIGHT), 1)
        self.assertIsNone(menu.find_mouse_target(LEFT))

    def test_a_click_opens_the_card_in_the_middle(self) -> None:
        menu = self.show_items(20)
        opened = window.ItemMenu()
        menu[0].result = opened
        self.click(CENTER)
        self.assertIs(window.current_menu, opened)

    def test_a_click_brings_another_card_to_the_middle(self) -> None:
        menu = self.show_items(20)
        target = menu.find_mouse_target(RIGHT)
        self.click(RIGHT)
        self.assertGreater(target, 0)
        self.assertEqual(menu.get_selected_index(), target)
        self.assertEqual([item.activations for item in menu.items], [0] * 20)

    def test_a_drag_or_a_click_beside_the_cards_does_nothing(self) -> None:
        menu = self.show_items(20)
        self.click(CENTER, RIGHT)
        self.click(FLOOR)
        self.assertEqual((menu[0].activations, menu.get_selected_index()), (0, 0))

    def test_the_wheel_scrolls(self) -> None:
        menu = self.show_items(20)
        self.send("wheel", steps=3)
        self.assertEqual(menu.get_selected_index(), 3)
        self.send("wheel", steps=-2)
        self.assertEqual(menu.get_selected_index(), 1)

    def test_the_right_and_back_buttons_go_back(self) -> None:
        for button in ["right", "back"]:
            first = self.show_items(3)
            window.enter_menu(window.ItemMenu())
            self.assertIsNot(window.current_menu, first)
            self.click(FLOOR, button=button)
            self.assertIs(window.current_menu, first)

    def test_a_top_bar_item_opens_its_menu_unless_it_is_disabled(self) -> None:
        menu = self.show_items(3)
        opened = window.ItemMenu()
        title, add = Item("Title"), Item("Add", opened)
        title.enabled = False
        for item, x in [(title, 0), (add, 400)]:
            item.x, item.y, item.w, item.h = x, 1020, 80, 60
            menu.top.append_left(item)
        self.click((40, 1050))
        self.assertEqual(title.activations, 0)
        self.click(ADD_ITEM)
        self.assertIs(window.current_menu, opened)

    def test_nothing_is_clicked_behind_a_dialog(self) -> None:
        menu = self.show_items(3)
        self.state.dialog = object()
        self.click(CENTER)
        self.assertEqual(menu[0].activations, 0)

    def show_game_menu(self):
        self.show_items(3)
        item = Item("Game")
        item.uuid = "game-uuid"
        item.configurations = list(CONFIGURATIONS)
        with mock.patch.object(GameMenu, "__init__", window.ItemMenu.__init__):
            menu = GameMenu()
        menu.append(item)
        menu.config_list = menu.navigatable = GameConfigList(None, item)
        menu.info_panel = GameInfoPanel()
        window.enter_menu(menu)
        return menu

    @staticmethod
    def row_pos(config_list, index):
        return next(
            (SIDEBAR_LEFT + 100, y + 30) for i, _, y in config_list.get_rows() if i == index
        )

    def test_the_game_menu_follows_the_pointer(self) -> None:
        config_list = self.show_game_menu().config_list
        titles = [item.title for item in config_list.items]
        last = titles.index("Variant 2")
        self.send("motion", self.row_pos(config_list, last))
        self.assertEqual(config_list.index, last)
        self.send("motion", self.row_pos(config_list, titles.index("Other Variants")))
        self.send("motion", CENTER)
        self.assertEqual(config_list.index, last)
        rows = [i for i, item in enumerate(config_list.items) if not item.group]
        for steps, row in [(-10, 0), (1, 1), (1, 2), (10, len(rows) - 1)]:
            self.send("wheel", steps=steps)
            self.assertEqual(config_list.index, rows[row])

    def test_the_wheel_scrolls_a_long_description_under_the_pointer(self) -> None:
        menu = self.show_game_menu()
        menu.info_panel.lines = [str(i) for i in range(30)]
        menu.info_panel.count = 10
        index = menu.config_list.index
        self.send("motion", LEFT)
        offsets = []
        for steps in [1, 1, 10, -1, -10]:
            self.send("wheel", steps=steps)
            offsets.append(menu.info_panel.offset)
        self.assertEqual(offsets, [3, 6, 20, 17, 0])
        self.assertEqual(menu.config_list.index, index)
        self.click(LEFT)
        self.assertIs(window.current_menu, menu)
        self.send("motion", self.row_pos(menu.config_list, index))
        self.assertIs(self.state.navigatable, menu.config_list)

    def test_a_click_activates_a_row_and_one_beside_the_game_menu_closes_it(self) -> None:
        menu = self.show_game_menu()
        with mock.patch.object(GameConfigList, "activate") as activate:
            self.click(self.row_pos(menu.config_list, 1))
        activate.assert_called_once_with()
        self.click(TITLE)
        self.assertIs(window.current_menu, menu)
        self.click(LEFT)
        self.assertIsNot(window.current_menu, menu)

    def test_a_click_on_the_controllers_page_starts_the_game(self) -> None:
        self.show_items(1)
        with mock.patch.object(InputMenu, "__init__", window.ItemMenu.__init__):
            menu = InputMenu()
        menu.append(Item("Game"))
        window.enter_menu(menu)
        with mock.patch.object(InputMenu, "run_game") as run_game:
            self.click(TITLE)
            run_game.assert_not_called()
            self.click(CENTER)
            run_game.assert_called_once_with()
