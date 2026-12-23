"""The menu FS-UAE Arcade opens at start: the one it showed last, kept in ArcadeMenu.json in the
Data folder as the path from the main menu down. For each menu of the path, the file has the item
selected in it and the item that opened the next menu, found again by class and title, or by UUID
for games. The path is opened again as far as its items still exist. Setting
arcade_remember_menu to 0 turns this off."""

import json
import os

from arcade.glui.itemmenu import ItemMenu
from arcade.glui.items import GameItem
from arcade.glui.topmenu import AddItem
from fsbc import settings
from fsgs.FSGSDirectories import FSGSDirectories

LAST_MENU_FILE_NAME = "ArcadeMenu.json"
REMEMBER_MENU_SETTING = "arcade_remember_menu"


def is_enabled():
    return settings.get(REMEMBER_MENU_SETTING) != "0"


def get_path():
    return os.path.join(FSGSDirectories.get_data_dir(), LAST_MENU_FILE_NAME)


def item_key(item):
    identifier = item.uuid if isinstance(item, GameItem) else item.title
    return f"{type(item).__name__}:{identifier}"


def find_item(items, key):
    return next((item for item in items if item_key(item) == key), None)


def get_menu_path(menu):
    """The path from the main menu down to menu, or to the list a game's menu was opened from;
    None when a menu of the path was not opened by an item, as the search results are not."""
    menus = list(menu.parents)
    if isinstance(menu, ItemMenu):
        menus.append(menu)
    if not menus or any(child.opening_item is None for child in menus[1:]):
        return None
    return {
        "selected": [item_key(path_menu.selected_item) for path_menu in menus],
        "opened": [item_key(child.opening_item) for child in menus[1:]],
    }


def save(menu):
    menu_path = get_menu_path(menu)
    if menu_path is None:
        return
    path = get_path()
    temp_path = f"{path}.{os.getpid()}.tmp"
    try:
        with open(temp_path, "w", encoding="UTF-8") as f:
            json.dump(menu_path, f)
        os.replace(temp_path, path)
    except OSError as e:
        print("[ARCADE] Could not save", path, e)
        if os.path.exists(temp_path):
            os.remove(temp_path)


def load():
    try:
        with open(get_path(), encoding="UTF-8") as f:
            menu_path = json.load(f)
        return list(menu_path["selected"]), list(menu_path["opened"])
    except FileNotFoundError:
        return [], []
    except (OSError, ValueError, KeyError, TypeError) as e:
        print("[ARCADE] Could not read", get_path(), e)
        return [], []


def restore(menu, enter_menu):
    """Opens the saved path from the main menu, menu, with enter_menu, and selects the saved item
    in each menu of it. Returns the last menu opened."""
    selected, opened = load()
    for index, key in enumerate(selected):
        item = find_item(menu.items, key)
        if item is not None:
            menu.set_selected_index(menu.items.index(item), immediate=True)
        if index >= len(opened):
            break
        add_items = [item for item in menu.top.left + menu.top.right if isinstance(item, AddItem)]
        item = find_item(menu.items + add_items, opened[index])
        if item is None or isinstance(item, GameItem):
            break
        new_menu = item.activate(menu)
        if not isinstance(new_menu, ItemMenu):
            break
        enter_menu(new_menu, item=item)
        menu = new_menu
    return menu
