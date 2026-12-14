"""SDL game controller mappings ("<guid>,<name>,a:b0,leftx:a0,dpup:h0.1,...") translated to the
universal gamepad, as a .fs-uae-controller file maps a joystick, for joysticks that no controller
file maps. FS-UAE 3 has the same translation (libfsemu/src/emu/sdlmapping.c), and its device
helper gives the Launcher SDL's mapping for each joystick."""

import json
import re

# An SDL binding's universal gamepad names: (neg, pos) for the ends of a stick axis, (None, pos)
# for a button or a trigger.
OUTPUTS: dict[str, tuple[str | None, str]] = {
    "a": (None, "south_button"),
    "b": (None, "east_button"),
    "x": (None, "west_button"),
    "y": (None, "north_button"),
    "back": (None, "select_button"),
    "guide": (None, "menu_button"),
    "start": (None, "start_button"),
    "leftstick": (None, "lstick_button"),
    "rightstick": (None, "rstick_button"),
    "leftshoulder": (None, "left_shoulder"),
    "rightshoulder": (None, "right_shoulder"),
    "dpup": (None, "dpad_up"),
    "dpdown": (None, "dpad_down"),
    "dpleft": (None, "dpad_left"),
    "dpright": (None, "dpad_right"),
    "leftx": ("lstick_left", "lstick_right"),
    "lefty": ("lstick_up", "lstick_down"),
    "rightx": ("rstick_left", "rstick_right"),
    "righty": ("rstick_up", "rstick_down"),
    "lefttrigger": (None, "left_trigger"),
    "righttrigger": (None, "right_trigger"),
}

HAT_DIRECTIONS = {1: "up", 2: "right", 4: "down", 8: "left"}

INPUT_RE = re.compile(r"([+-]?)([abh])([0-9]+)(?:\.([0-9]+))?(~?)")

SDL_MAPPING_FIELD = " SDLMapping: "


def translate_binding(binding: str) -> list[tuple[str, str]]:
    """The items for one binding ("leftx:a0", "+rightx:b3", "dpup:h0.1", "lefttrigger:+a2",
    "righty:a3~"), or none when it is not the universal gamepad's or does not parse. An input
    with one pressed end (a button, a hat direction, half an axis) takes the output's pos name, or
    its neg name for an output half ("-leftx"); a whole axis gives a stick axis both names,
    swapped when inverted, and anything else its pos name at the end that presses it."""
    name, colon, value = binding.partition(":")
    if not colon:
        return []
    output_half = ""
    if name[:1] in ("+", "-"):
        output_half, name = name[0], name[1:]
    if name not in OUTPUTS:
        return []
    neg, pos = OUTPUTS[name]
    if output_half and neg is None:
        return []
    single = neg if output_half == "-" else pos
    assert single is not None
    both_ends = neg is not None and not output_half

    match = INPUT_RE.fullmatch(value)
    if match is None:
        return []
    input_half, kind, index, hat_mask, inverted = match.groups()
    if kind == "b" and not input_half and hat_mask is None and not inverted:
        return [(f"button_{index}", single)]
    if kind == "h" and not input_half and hat_mask is not None and not inverted:
        direction = HAT_DIRECTIONS.get(int(hat_mask))
        if direction is None:
            return []
        return [(f"hat_{index}_{direction}", single)]
    if kind == "a" and hat_mask is None:
        if input_half:
            return [(f"axis_{index}_{'pos' if input_half == '+' else 'neg'}", single)]
        if both_ends:
            assert neg is not None
            if inverted:
                neg, pos = pos, neg
            return [(f"axis_{index}_neg", neg), (f"axis_{index}_pos", pos)]
        return [(f"axis_{index}_{'neg' if inverted else 'pos'}", single)]
    return []


def sdl_mapping_to_config(mapping: str) -> str | None:
    """The [default] section of a controller file for the mapping: "include = universal_gamepad"
    and an item per binding ("button_0 = south_button", "axis_1_neg = lstick_up", "hat_0_left =
    dpad_left"). Bindings that the universal gamepad does not have (misc1, paddle1, touchpad...)
    and fields that are not bindings (platform, crc...) are left out. None when no binding was
    translated."""
    lines = ["[default]", "include = universal_gamepad"]
    fields = mapping.split(",")
    # The GUID and the name come first.
    for field in fields[2:]:
        for key, value in translate_binding(field.strip()):
            lines.append(f"{key} = {value}")
    if len(lines) == 2:
        return None
    return "\n".join(lines) + "\n"


def sdl_mapping_from_buttons_line(line: str) -> str:
    """SDL's mapping at the end of a Buttons line from fs-uae-device-helper --list
    ('Buttons: 11 Hats: 1 Axes: 6 Balls: 0 GUID: <guid> SDLMapping: "<mapping>"', quoted and
    escaped as in JSON), or an empty string when the line has none."""
    _, found, value = line.partition(SDL_MAPPING_FIELD)
    if not found:
        return ""
    try:
        mapping = json.loads(value)
    except ValueError:
        return ""
    return mapping if isinstance(mapping, str) else ""
