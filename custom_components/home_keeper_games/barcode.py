"""The pure part of the barcode lookup.

The lookup turns an EAN or UPC into a game name, then the IGDB search finds the
game. UPCitemdb (``GET /lookup?upc=<code>``, with no key) gives the title of the
product in a shop, such as "Super Mario Odyssey - Nintendo Switch, Standard
Edition". :func:`clean_title` removes the platform and edition words.

``barcode_client.py`` sends the request. This module reads the reply and
imports no Home Assistant code.
"""

from __future__ import annotations

import re
from typing import Any

UPCITEMDB = "upcitemdb"

#: Words after a console name that make it part of a game name: "Wii Sports".
_IN_A_NAME = r"(?!\s+(?:sports|fit|play|party|music)\b)"

#: The words of a shop title that name a platform, and the platform of the library
#: for each. A longer name comes before a shorter one: "Wii U" before "Wii". A brand
#: alone names no platform, because a shop writes "Xbox" for each Xbox console.
_PLATFORM_WORDS: tuple[tuple[str, str | None], ...] = (
    (r"(?:sony\s+)?playstation\s*5|ps\s?5", "ps5"),
    (r"(?:sony\s+)?playstation\s*4|ps\s?4", "ps4"),
    (r"(?:sony\s+)?playstation\s*3|ps\s?3", "ps3"),
    (r"(?:sony\s+)?playstation\s*2|ps\s?2", "ps2"),
    (r"(?:sony\s+)?playstation\s*(?:1|one)|ps\s?1|ps\s?one|psx", "ps1"),
    (r"(?:sony\s+)?(?:playstation|ps)\s*vita", "ps_vita"),
    (r"(?:sony\s+)?(?:playstation\s+portable|psp)", "psp"),
    (r"(?:nintendo\s+)?switch\s*2", "switch2"),
    (r"(?:nintendo\s+)?switch(?:\s+oled)?" + _IN_A_NAME, "switch"),
    (r"(?:nintendo\s+)?wii\s*u", "wii_u"),
    (r"(?:nintendo\s+)?wii" + _IN_A_NAME, "wii"),
    (r"(?:nintendo\s+)?game\s*cube", "gamecube"),
    (r"nintendo\s*64|n64", "n64"),
    (r"super\s+(?:nintendo(?:\s+entertainment\s+system)?|nes)|snes", "snes"),
    (r"nintendo\s+entertainment\s+system|(?:nintendo\s+)?nes", "nes"),
    (r"(?:new\s+)?(?:nintendo\s+)?[23]ds(?:\s+xl)?", "3ds"),
    (r"(?:nintendo\s+)?dsi?", "ds"),
    (r"(?:nintendo\s+)?game\s*boy\s+advance|gba", "game_boy_advance"),
    (r"(?:nintendo\s+)?game\s*boy\s+colou?r|gbc", "game_boy_color"),
    (r"(?:nintendo\s+)?game\s*boy", "game_boy"),
    (r"(?:microsoft\s+)?xbox\s+series\s+(?:x\s*\|\s*s|x\s*/\s*s|x|s)", "xbox_series"),
    (r"(?:microsoft\s+)?xbox\s+one", "xbox_one"),
    (r"(?:microsoft\s+)?xbox\s*360", "xbox_360"),
    (r"(?:microsoft\s+)?(?:original\s+xbox|xbox\s+(?:original|classic))", "xbox"),
    (r"(?:sega\s+)?dreamcast", "dreamcast"),
    (r"sega\s+saturn", "saturn"),
    (r"(?:sega\s+)?mega\s*drive|sega\s+genesis", "mega_drive"),
    (r"(?:sega\s+)?master\s+system", "master_system"),
    (r"(?:sega\s+)?game\s+gear", "game_gear"),
    (r"pc(?:\s+dvd)?|windows", "pc"),
    (r"(?:sony\s+)?playstation|nintendo|xbox", None),
)

#: The words of a shop title that are not part of the game name.
_NOISE = (
    r"(?:standard|deluxe|gold|limited|collector'?s|day\s+one|launch|complete"
    r"|ultimate|special|premium|definitive|game\s+of\s+the\s+year|goty)"
    r"\s+edition",
    r"edici[oó]n\s+(?:est[aá]ndar|limitada|deluxe|coleccionista|especial|day\s+one)",
    r"[eé]dition\s+(?:standard|limit[eé]e|deluxe|collector)",
    r"pegi\s*\d+",
    r"usk\s*\d+",
    r"(?:video\s*game|videojuego|jeu\s+vid[eé]o)",
    r"versi[oó]n\s+espa[nñ]ola",
    r"\b(?:pal|ntsc)\b",
)

# The dashes are a hyphen, an en dash (U+2013) and an em dash (U+2014).
_SEPARATORS = re.compile(r"\s+[-\u2013\u2014|]\s+|,\s+|/\s+")
_BRACKETS = re.compile(r"[(\[{][^)\]}]*[)\]}]")
_EDGE = " -\u2013\u2014|,:;/+."
MAX_TITLE = 200


def lookup_code(code: str | None) -> str | None:
    """The code if the lookup service can read it (8 to 14 digits), else None."""
    if code and code.isdigit() and 8 <= len(code) <= 14:
        return code
    return None


def text_platform(text: str) -> str | None:
    """The platform that a shop title names, or None."""
    for pattern, platform in _PLATFORM_WORDS:
        if platform and re.search(rf"\b(?:{pattern})\b", text, re.IGNORECASE):
            return platform
    return None


def clean_title(text: str) -> str:
    """The game name in a shop title, or "" when nothing is left."""
    text = _BRACKETS.sub(" ", str(text or ""))
    parts = [p for p in _SEPARATORS.split(text) if p.strip()]
    kept: list[str] = []
    for index, part in enumerate(parts):
        cleaned = _strip_noise(part)
        # A part after the 1st that had platform or edition words is shop text.
        if index and cleaned != _squash(part):
            continue
        if cleaned:
            kept.append(cleaned)
    return " - ".join(kept)[:MAX_TITLE].strip(_EDGE)


def _strip_noise(text: str) -> str:
    for pattern, _platform in _PLATFORM_WORDS:
        text = re.sub(rf"\b(?:{pattern})\b", " ", text, flags=re.IGNORECASE)
    for pattern in _NOISE:
        text = re.sub(pattern, " ", text, flags=re.IGNORECASE)
    return _squash(text)


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip(_EDGE)


def upcitemdb_match(body: Any) -> dict[str, Any] | None:
    """``{title, platform}`` of the 1st item of a UPCitemdb reply, or None."""
    items = body.get("items") if isinstance(body, dict) else None
    for item in items if isinstance(items, list) else []:
        raw = str(item.get("title") or "") if isinstance(item, dict) else ""
        title = clean_title(raw)
        if title:
            return {"title": title, "platform": text_platform(raw)}
    return None
