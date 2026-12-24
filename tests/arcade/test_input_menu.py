"""FS-UAE Arcade's controller screen follows the controllers plugged in and
removed while it is shown. Run from the repository's root with:

python3 -m unittest discover -s tests/arcade -v
"""

import unittest
from types import SimpleNamespace
from unittest import mock

from arcade.glui import inputmenu
from arcade.glui.input import InputHandler
from arcade.glui.inputmenu import InputMenu
from fsgs.drivers.gamedriver import GameDriver, Port
from fsgs.input.device import Device
from fsgs.input.devicemanager import DeviceManager

KEYBOARD = "Keyboard"
MOUSE = "Mouse"
PAD = "Pad"


def create_device(name):
    device = Device()
    device.id = device.name = name
    device.configure = mock.Mock(return_value={})
    return device


def create_port(name):
    port = Port(name)
    port.types = [{"type": name, "description": name, "mapping_name": name}]
    return port


class InputMenuTestCase(unittest.TestCase):
    def setUp(self):
        self.manager = DeviceManager(None)
        self.listener = SimpleNamespace(device_manager=self.manager, check_time=1.0)
        patches = [
            mock.patch.object(InputHandler, "event_listener", self.listener),
            mock.patch.object(InputHandler, "last_device", KEYBOARD),
            mock.patch.object(InputMenu, "use_game_center_item", return_value=False),
            mock.patch.object(inputmenu.Menu, "__init__", self.init_menu),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.plug(KEYBOARD, MOUSE)
        self.driver = GameDriver.__new__(GameDriver)
        self.driver.ports = [create_port("Joystick"), create_port("Mouse")]
        self.menu = InputMenu(mock.Mock(), self.driver)

    @staticmethod
    def init_menu(menu):
        menu.items = []
        menu.top = mock.Mock(left=[], right=[])

    def plug(self, *names):
        self.manager.devices.extend(create_device(name) for name in names)

    def settle(self):
        self.listener.check_time += 1.0
        self.menu.update()

    def plugged_in(self):
        return [port.device_id for port in self.driver.ports]

    def shown(self):
        return [device.id for device in self.menu.devices]

    def test_a_new_controller_is_offered_once_the_devices_have_settled(self):
        self.plug(PAD)
        self.menu.update()
        self.assertEqual([KEYBOARD, MOUSE], self.shown())
        self.settle()
        self.assertEqual([KEYBOARD, MOUSE, PAD], self.shown())
        self.assertEqual(0, self.menu.device_data[PAD]["port"])
        self.assertTrue(self.menu.device_data[PAD]["ok"])
        self.assertEqual([KEYBOARD, MOUSE], self.plugged_in())

    def test_the_new_controller_can_be_plugged_in(self):
        self.plug(PAD)
        self.settle()
        InputHandler.last_device = PAD
        self.menu.activate()
        self.assertEqual([PAD, MOUSE], self.plugged_in())

    def test_a_removed_controller_leaves_its_port(self):
        self.test_the_new_controller_can_be_plugged_in()
        self.manager.remove_all_devices()
        self.menu.update()
        self.assertEqual([PAD, MOUSE], self.plugged_in())
        self.plug(KEYBOARD, MOUSE)
        self.settle()
        self.assertEqual([KEYBOARD, MOUSE], self.shown())
        self.assertEqual([None, MOUSE], self.plugged_in())
        self.assertIsNone(self.driver.ports[0].device)

    def test_the_choices_are_kept_when_the_devices_are_listed_again(self):
        self.test_the_new_controller_can_be_plugged_in()
        self.manager.remove_all_devices()
        self.plug(MOUSE, PAD, KEYBOARD)
        self.settle()
        self.assertEqual([PAD, MOUSE], self.plugged_in())
        self.assertIs(self.manager.devices[1], self.driver.ports[0].device)


if __name__ == "__main__":
    unittest.main()
