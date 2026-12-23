"""What FS-UAE Arcade's game screen tells about a game, from its database values."""

import re

from arcade.glui.items import genre_titles
from arcade.resources import gettext

ELLIPSIS = "\u2026"
BULLET = "\u2022 "
PLAYERS_RE = re.compile(r"^(\d+)\s*-\s*(\d+)\s*\((\d+)\)$")
HTML_TAG_RE = re.compile(r"<[^>]+>")
LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
EMPHASIS_RE = re.compile(r"\*{1,3}(\S(?:[^*\n]*?\S)?)\*{1,3}")
QUOTE_RE = re.compile(r"^[ \t]*>[ \t]?", re.MULTILINE)
PARAGRAPH_RE = re.compile(r"\n\s*\n")
LIST_ITEM_RE = re.compile(r"^\s*(?:[*+-]|\d+\.)\s")
BULLET_RE = re.compile(r"^\s*[*+-]\s+")


def format_players(players):
    match = PLAYERS_RE.match(players.strip())
    if match is None:
        return players.strip()
    least, most, at_once = match.groups()
    if at_once == "1":
        return gettext("{0}-{1}, taking turns").format(least, most)
    return gettext("{0}-{1}, {2} at once").format(least, most, at_once)


def info_rows(values):
    tags = [tag.strip() for tag in values.get("tags", "").split(",")]
    rows = [
        (gettext("Genre"), ", ".join(genre_titles(tags))),
        (gettext("Developer"), values.get("developer", "")),
        (gettext("Publisher"), values.get("publisher", "")),
        (gettext("Players"), format_players(values.get("players", ""))),
    ]
    return [(label, value.strip()) for label, value in rows if value.strip()]


def game_description(values):
    """The game's description as plain text: paragraphs apart, list items on their own lines.
    The database writes it in Markdown, with hard-wrapped quotes from the game box."""
    text = values.get("__long_description", "") or values.get("description", "")
    text = text.replace("\r\n", "\n").replace("\xa0", " ")
    text = HTML_TAG_RE.sub("", text)
    text = LINK_RE.sub(r"\1", text)
    text = EMPHASIS_RE.sub(r"\1", text)
    text = QUOTE_RE.sub("", text)
    paragraphs = []
    for paragraph in PARAGRAPH_RE.split(text):
        lines = paragraph.strip("\n").split("\n")
        if LIST_ITEM_RE.match(lines[0]):
            items = []
            for line in lines:
                if items and not LIST_ITEM_RE.match(line):
                    items[-1] += " " + line
                else:
                    items.append(BULLET_RE.sub(BULLET, line))
            paragraphs.append("\n".join(" ".join(item.split()) for item in items))
        else:
            paragraphs.append(" ".join(paragraph.split()))
    return "\n\n".join(paragraph for paragraph in paragraphs if paragraph)


def wrap_text(text, width, measure):
    lines = []
    for paragraph in text.split("\n") if text else []:
        if not paragraph.strip():
            lines.append("")
            continue
        line = ""
        for word in [word for word in paragraph.split(" ") if word]:
            candidate = line + " " + word if line else word
            if line and measure(candidate) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
    return lines


def shorten(text, width, measure):
    if measure(text) <= width:
        return text
    words = text.split()
    while len(words) > 1 and measure(" ".join(words) + ELLIPSIS) > width:
        words.pop()
    return " ".join(words) + ELLIPSIS
