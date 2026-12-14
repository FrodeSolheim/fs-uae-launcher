"""SDL game controller mappings translated to the universal gamepad (FS-UAE 3 tests the same
translation cases in tests/sdl-mapping/sdlmapping_test.c), read from fs-uae-device-helper's
output, and used when no config file matches a joystick. Run from the repository's root with:

python3 -m unittest discover -s tests/input -v
"""

import unittest
from pathlib import Path
from unittest import mock

from fsgs.input.enumeratehelper import EnumerateHelper
from fsgs.input.inputdevice import InputDevice
from fsgs.input.sdlmapping import sdl_mapping_from_buttons_line, sdl_mapping_to_config
from launcher.devicemanager import DeviceManager

ROOT_DIR = Path(__file__).resolve().parents[2]
INPUT_DIR = ROOT_DIR / "share" / "fs-uae-launcher" / "resources" / "fsgs" / "res" / "input"

GUID = "030000005e0400008e02000010010000"
HEADER = "[default]\ninclude = universal_gamepad\n"

XBOX_360 = (
    GUID + ",Xbox 360 Controller,a:b0,b:b1,back:b6,dpdown:h0.4,dpleft:h0.8,dpright:h0.2,"
    "dpup:h0.1,guide:b8,leftshoulder:b4,leftstick:b9,lefttrigger:a2,leftx:a0,lefty:a1,"
    "rightshoulder:b5,rightstick:b10,righttrigger:a5,rightx:a3,righty:a4,start:b7,x:b2,y:b3,"
    "platform:Linux,"
)

HELPER_OUTPUT = (
    "# FS-UAE Device Helper 3.3.0\n"
    "# Keyboards:\n"
    "K: Keyboard\n"
    "# Mice:\n"
    "M: Mouse\n"
    "# Joysticks:\n"
    "# Added 462 mappings from the bundled gamecontrollerdb.txt\n"
    "J: Xbox 360 Controller\n"
    f"   Buttons: 11 Hats: 1 Axes: 6 Balls: 0 GUID: {GUID} "
    f'SDLMapping: "{GUID},Xbox \\"360\\" Controller,a:b0,b:b1"\n'
    '   SDLName: "Xbox 360 Controller"\n'
    "J: Old Joystick\n"
    "   Buttons: 2 Hats: 0 Axes: 2 Balls: 0 GUID: 4300a03b56ae4b6dbdbf2030995ec9b0\n"
    '   SDLName: "Old Joystick"\n'
    "# End\n"
)


class TranslationTestCase(unittest.TestCase):
    def check(self, mapping: str, expected: str | None) -> None:
        self.assertEqual(sdl_mapping_to_config(mapping), expected)

    def test_buttons_hats_whole_axes_and_triggers_on_axes(self) -> None:
        self.check(
            XBOX_360,
            HEADER + "button_0 = south_button\n"
            "button_1 = east_button\n"
            "button_6 = select_button\n"
            "hat_0_down = dpad_down\n"
            "hat_0_left = dpad_left\n"
            "hat_0_right = dpad_right\n"
            "hat_0_up = dpad_up\n"
            "button_8 = menu_button\n"
            "button_4 = left_shoulder\n"
            "button_9 = lstick_button\n"
            "axis_2_pos = left_trigger\n"
            "axis_0_neg = lstick_left\n"
            "axis_0_pos = lstick_right\n"
            "axis_1_neg = lstick_up\n"
            "axis_1_pos = lstick_down\n"
            "button_5 = right_shoulder\n"
            "button_10 = rstick_button\n"
            "axis_5_pos = right_trigger\n"
            "axis_3_neg = rstick_left\n"
            "axis_3_pos = rstick_right\n"
            "axis_4_neg = rstick_up\n"
            "axis_4_pos = rstick_down\n"
            "button_7 = start_button\n"
            "button_2 = west_button\n"
            "button_3 = north_button\n",
        )

    def test_half_axes_as_inputs(self) -> None:
        self.check(
            GUID + ",Pad,dpleft:-a6,dpright:+a6,dpup:-a7,dpdown:+a7,lefttrigger:+a2,"
            "righttrigger:-a5",
            HEADER + "axis_6_neg = dpad_left\n"
            "axis_6_pos = dpad_right\n"
            "axis_7_neg = dpad_up\n"
            "axis_7_pos = dpad_down\n"
            "axis_2_pos = left_trigger\n"
            "axis_5_neg = right_trigger\n",
        )

    def test_inverted_axes(self) -> None:
        self.check(
            GUID + ",Pad,lefty:a1~,righttrigger:a5~",
            HEADER
            + "axis_1_neg = lstick_down\naxis_1_pos = lstick_up\naxis_5_neg = right_trigger\n",
        )

    def test_halves_of_a_stick_axis_as_outputs(self) -> None:
        self.check(
            GUID + ",Pad,-leftx:b14,+leftx:b15,-lefty:h0.1,+lefty:h0.4,-rightx:-a3,+rightx:+a3,"
            "+righty:a4",
            HEADER + "button_14 = lstick_left\n"
            "button_15 = lstick_right\n"
            "hat_0_up = lstick_up\n"
            "hat_0_down = lstick_down\n"
            "axis_3_neg = rstick_left\n"
            "axis_3_pos = rstick_right\n"
            "axis_4_pos = rstick_down\n",
        )

    def test_a_whole_stick_axis_from_a_button_and_buttons_from_axes(self) -> None:
        self.check(
            GUID + ",Pad,leftx:b3,a:a2,x:-a1",
            HEADER
            + "button_3 = lstick_right\naxis_2_pos = south_button\naxis_1_neg = west_button\n",
        )

    def test_what_the_universal_gamepad_lacks_and_non_bindings_are_left_out(self) -> None:
        self.check(
            GUID + ",Pad,a:b0,misc1:b11,paddle1:b12,touchpad:b13,crc:1234,"
            "hint:!SDL_GAMECONTROLLER_USE_BUTTON_LABELS:=1,sdk>=:29,platform:Windows",
            HEADER + "button_0 = south_button\n",
        )

    def test_a_half_trigger_output_and_inputs_that_do_not_parse(self) -> None:
        self.check(
            GUID + ",Pad,+lefttrigger:b6,b:,x:bb,y:h0.3,back:h0,start:b4~,guide:q1,a:b0",
            HEADER + "button_0 = south_button\n",
        )

    def test_no_binding_at_all(self) -> None:
        self.check(GUID + ",Pad,platform:Linux,", None)
        self.check(GUID + ",Pad", None)
        self.check(GUID, None)
        self.check("", None)


class HelperOutputTestCase(unittest.TestCase):
    def test_the_mapping_at_the_end_of_the_buttons_line(self) -> None:
        line = (
            f"Buttons: 11 Hats: 1 Axes: 6 Balls: 0 GUID: {GUID} "
            f'SDLMapping: "{GUID},A \\"B\\" \\\\C,a:b0"'
        )
        self.assertEqual(sdl_mapping_from_buttons_line(line), f'{GUID},A "B" \\C,a:b0')

    def test_an_empty_or_missing_mapping(self) -> None:
        line = f"Buttons: 11 Hats: 1 Axes: 6 Balls: 0 GUID: {GUID}"
        self.assertEqual(sdl_mapping_from_buttons_line(line + ' SDLMapping: ""'), "")
        self.assertEqual(sdl_mapping_from_buttons_line(line), "")
        self.assertEqual(sdl_mapping_from_buttons_line(line + ' SDLMapping: "a'), "")

    def helper_process(self) -> mock.Mock:
        process = mock.Mock(returncode=0)
        process.communicate.return_value = (HELPER_OUTPUT.encode("UTF-8"), b"")
        return process

    def test_enumerate_helper_keeps_the_mapping(self) -> None:
        helper = EnumerateHelper()
        with mock.patch(
            "fsgs.input.enumeratehelper.FSUAEDeviceHelper.start_with_args",
            return_value=self.helper_process(),
        ):
            helper.init_fsuae()
        self.assertEqual(
            [d.name for d in helper.devices],
            ["Keyboard", "Mouse", "Xbox 360 Controller", "Old Joystick"],
        )
        xbox, old = helper.joystick_devices
        self.assertEqual(xbox.sdl_mapping, f'{GUID},Xbox "360" Controller,a:b0,b:b1')
        self.assertEqual(xbox.buttons, 11)
        self.assertEqual(old.sdl_mapping, "")

    def test_device_manager_keeps_the_mapping(self) -> None:
        with (
            mock.patch.multiple(
                DeviceManager,
                device_ids=[],
                device_names=[],
                device_types=[],
                device_name_count={},
                joystick_data={},
                sdl_names={},
            ),
            mock.patch(
                "launcher.devicemanager.FSUAEDeviceHelper.start_with_args",
                return_value=self.helper_process(),
            ),
        ):
            DeviceManager.init_fsuae()
            self.assertEqual(
                DeviceManager.device_names,
                ["Keyboard", "Mouse", "Xbox 360 Controller", "Old Joystick"],
            )
            self.assertEqual(
                DeviceManager.joystick_sdl_mapping("Xbox 360 Controller"),
                f'{GUID},Xbox "360" Controller,a:b0,b:b1',
            )
            self.assertEqual(DeviceManager.joystick_guid("Xbox 360 Controller"), GUID)
            self.assertEqual(DeviceManager.joystick_sdl_mapping("Old Joystick"), "")


class ConfigureTestCase(unittest.TestCase):
    """InputDevice uses SDL's mapping when no config file matches the joystick."""

    def configure(self, name: str, sdl_mapping: str) -> dict[str, str]:
        configs = {"universal_gamepad": str(INPUT_DIR / "universal_gamepad.conf")}
        with mock.patch.object(InputDevice, "get_config_files", return_value=configs):
            device = InputDevice(
                "menu",
                name + " #MENU",
                [],
                sdl_name=name,
                version=2,
                buttons=11,
                axes=6,
                hats=1,
                sdl_mapping=sdl_mapping,
            )
        return device.get_config()

    def test_the_menu_config_from_sdl_mapping(self) -> None:
        config = self.configure("Xbox 360 Controller", XBOX_360)
        self.assertEqual(config["button_0"], "primary")
        self.assertEqual(config["button_1"], "back")
        self.assertEqual(config["hat_0_up"], "up")
        self.assertEqual(config["axis_0_neg"], "left")
        self.assertEqual(config["axis_1_pos"], "down")
        self.assertEqual(config["button_7"], "start")

    def test_no_config_without_a_mapping(self) -> None:
        with self.assertRaises(InputDevice.MissingPlatformSupportException):
            self.configure("Unknown Pad", "")


if __name__ == "__main__":
    unittest.main()
