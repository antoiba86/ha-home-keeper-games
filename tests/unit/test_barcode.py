"""Unit tests for the barcode lookup: the replies, the shop titles and the order."""

from __future__ import annotations

import ex.barcode as b
import pytest


@pytest.mark.parametrize(
    ("code", "out"),
    [
        ("0711719577966", "0711719577966"),
        ("12345678", "12345678"),
        ("12345678901234", "12345678901234"),
        ("1234567", None),
        ("123456789012345", None),
        ("ABC12345", None),
        ("", None),
        (None, None),
    ],
)
def test_lookup_code(code, out) -> None:
    assert b.lookup_code(code) == out


@pytest.mark.parametrize(
    ("first", "token", "order"),
    [
        ("scandex", True, ["scandex", "upcitemdb"]),
        (None, True, ["scandex", "upcitemdb"]),
        ("upcitemdb", True, ["upcitemdb", "scandex"]),
        ("scandex", False, ["upcitemdb"]),
        ("upcitemdb", False, ["upcitemdb"]),
    ],
)
def test_source_order(first, token, order) -> None:
    assert b.source_order(first, token) == order


@pytest.mark.parametrize(
    ("text", "title"),
    [
        (
            "Super Mario Odyssey - Nintendo Switch, Standard Edition",
            "Super Mario Odyssey",
        ),
        ("Hades (PS5)", "Hades"),
        ("Elden Ring Edición Estándar PS4 PEGI 16", "Elden Ring"),
        (
            "Sony PlayStation 5 Marvel's Spider-Man 2 Standard Edition",
            "Marvel's Spider-Man 2",
        ),
        ("Halo Infinite [Xbox Series X|S] Video Game", "Halo Infinite"),
        ("Forza Horizon 5 Xbox One / Xbox Series X", "Forza Horizon 5"),
        ("Mario Kart World - Nintendo Switch 2", "Mario Kart World"),
        ("Ratchet & Clank - Rift Apart", "Ratchet & Clank - Rift Apart"),
        (
            "Zelda: Tears of the Kingdom | Switch OLED | PAL",
            "Zelda: Tears of the Kingdom",
        ),
        ("Cyberpunk 2077 Day One Edition PC DVD USK 18", "Cyberpunk 2077"),
        ("FIFA 23 Versión Española Édition Standard", "FIFA 23"),
        (
            "Ni no Kuni: La ira de la Bruja Blanca \u2013 PS3",
            "Ni no Kuni: La ira de la Bruja Blanca",
        ),
        ("Gran Turismo 7 \u2014 PlayStation 4", "Gran Turismo 7"),
        ("Super   Mario  Odyssey", "Super Mario Odyssey"),
        ("Hades: PS5 - Rift", "Hades - Rift"),
        ("Hades - PS5 - Bonus Pack", "Hades - Bonus Pack"),
        ("PlayStation 5", ""),
        ("", ""),
        (None, ""),
    ],
)
def test_clean_title(text, title) -> None:
    assert b.clean_title(text) == title


def test_clean_title_cuts_a_long_title() -> None:
    assert b.clean_title("A" * 300) == "A" * 200
    # A cut that ends in a separator drops it.
    assert b.clean_title("A" * 198 + " - B") == "A" * 198


@pytest.mark.parametrize(
    ("text", "platform"),
    [
        ("Hades PS5", "ps5"),
        ("Hades - Sony PlayStation 4", "ps4"),
        ("Hades PS3", "ps3"),
        ("Mario Kart World - Nintendo Switch 2", "switch2"),
        ("Zelda Switch OLED", "switch"),
        ("Halo (Xbox Series X|S)", "xbox_series"),
        ("Halo Xbox One", "xbox_one"),
        ("Doom PC DVD", "pc"),
        ("Doom for Windows", "pc"),
        ("Doom Nintendo", None),
        ("Doom", None),
        ("Spspy", None),
    ],
)
def test_text_platform(text, platform) -> None:
    assert b.text_platform(text) == platform


def test_scandex_match() -> None:
    body = {
        "id": 87859,
        "source": "import",
        "igdb_metadata": {
            "id": 26758,
            "name": " Super Mario Odyssey ",
            "platform": {"id": 130, "name": "Nintendo Switch"},
        },
    }
    assert b.scandex_match(body) == {
        "title": "Super Mario Odyssey",
        "platform": "switch",
    }
    unknown = {"igdb_metadata": {"name": "Hades", "platform": {"id": 999}}}
    assert b.scandex_match(unknown) == {"title": "Hades", "platform": None}
    loose = {"igdb_metadata": {"name": "Hades", "platform": "PS5"}}
    assert b.scandex_match(loose) == {"title": "Hades", "platform": None}
    text_id = {"igdb_metadata": {"name": "Hades", "platform": {"id": "167"}}}
    assert b.scandex_match(text_id) == {"title": "Hades", "platform": None}
    assert b.scandex_match({"igdb_metadata": {"name": "X" * 300}})["title"] == "X" * 200


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        {"status": "unmatched", "igdb_metadata": None},
        {"igdb_metadata": {"name": "  "}},
        {"igdb_metadata": {"name": None}},
        {"message": "This barcode does not exist yet."},
    ],
)
def test_scandex_no_match(body) -> None:
    assert b.scandex_match(body) is None


def test_upcitemdb_match_takes_the_first_item_with_a_name() -> None:
    body = {
        "code": "OK",
        "items": [
            "not an item",
            {"title": "PlayStation 5"},
            {"title": None},
            {"title": "Hades - PS5, Standard Edition"},
            {"title": "Hades II"},
        ],
    }
    assert b.upcitemdb_match(body) == {"title": "Hades", "platform": "ps5"}
    assert b.upcitemdb_match({"items": [{"title": "Celeste"}]}) == {
        "title": "Celeste",
        "platform": None,
    }


@pytest.mark.parametrize(
    "body", [None, [], {}, {"items": None}, {"items": "x"}, {"items": []}]
)
def test_upcitemdb_no_match(body) -> None:
    assert b.upcitemdb_match(body) is None
