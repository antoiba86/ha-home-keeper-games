"""The pure part of the barcode lookup.

The lookup turns an EAN or UPC into a game name, then the IGDB search finds the
game. 2 services can give the name:

- ScanDex (``GET /lookup?value=<code>``, with a token) gives the IGDB name and
  platform of the game. Only the name and the platform are used.
- UPCitemdb (``GET /lookup?upc=<code>``, with no key) gives the title of the
  product in a shop, such as "Super Mario Odyssey - Nintendo Switch, Standard
  Edition". :func:`clean_title` removes the platform and edition words.

``barcode_client.py`` sends the requests. This module reads the replies and
imports no Home Assistant code.
"""

from __future__ import annotations

import re
from typing import Any

from .catalog import IGDB_PLATFORMS

SCANDEX = "scandex"
UPCITEMDB = "upcitemdb"

_PLATFORM_BY_IGDB = {igdb: platform for platform, igdb in IGDB_PLATFORMS.items()}

#: The words of a shop title that name a platform, longest first, and the
#: platform of the library for each.
_PLATFORM_WORDS: tuple[tuple[str, str | None], ...] = (
    (r"(?:sony\s+)?playstation\s*5|ps\s?5", "ps5"),
    (r"(?:sony\s+)?playstation\s*4|ps\s?4", "ps4"),
    (r"(?:sony\s+)?playstation\s*3|ps\s?3", "ps3"),
    (r"(?:nintendo\s+)?switch\s*2", "switch2"),
    (r"(?:nintendo\s+)?switch(?:\s+oled)?", "switch"),
    (r"(?:microsoft\s+)?xbox\s+series\s+(?:x\s*\|\s*s|x\s*/\s*s|x|s)", "xbox_series"),
    (r"(?:microsoft\s+)?xbox\s+one", "xbox_one"),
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
    """The code if a lookup service can read it (8 to 14 digits), else None."""
    if code and code.isdigit() and 8 <= len(code) <= 14:
        return code
    return None


def source_order(first: str | None, has_token: bool) -> list[str]:
    """The services to ask, in order. ScanDex needs the token."""
    order = [SCANDEX, UPCITEMDB] if first != UPCITEMDB else [UPCITEMDB, SCANDEX]
    return [s for s in order if s != SCANDEX or has_token]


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


def scandex_match(body: Any) -> dict[str, Any] | None:
    """``{title, platform}`` of a ScanDex reply, or None for no match."""
    meta = body.get("igdb_metadata") if isinstance(body, dict) else None
    if not isinstance(meta, dict):
        return None
    title = str(meta.get("name") or "").strip()[:MAX_TITLE]
    if not title:
        return None
    platform = meta.get("platform")
    igdb = platform.get("id") if isinstance(platform, dict) else None
    found = _PLATFORM_BY_IGDB.get(igdb) if isinstance(igdb, int) else None
    return {"title": title, "platform": found}


def upcitemdb_match(body: Any) -> dict[str, Any] | None:
    """``{title, platform}`` of the 1st item of a UPCitemdb reply, or None."""
    items = body.get("items") if isinstance(body, dict) else None
    for item in items if isinstance(items, list) else []:
        raw = str(item.get("title") or "") if isinstance(item, dict) else ""
        title = clean_title(raw)
        if title:
            return {"title": title, "platform": text_platform(raw)}
    return None
