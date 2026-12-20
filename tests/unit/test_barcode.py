"""Unit tests for the barcode lookup: the reply and the shop titles."""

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
        ("Wii Sports (Nintendo Wii)", "Wii Sports"),
        ("Wii Sports Resort - Nintendo Wii", "Wii Sports Resort"),
        ("Nintendo Switch Sports - Nintendo Switch", "Switch Sports"),
        ("Super Mario World - Super Nintendo", "Super Mario World"),
        ("Halo 2 - Xbox", "Halo 2"),
        ("Genesis Noir PS4", "Genesis Noir"),
        ("Sonic the Hedgehog Sega Genesis", "Sonic the Hedgehog"),
        ("Tetris - Nintendo Game Boy", "Tetris"),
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
        ("God of War PlayStation 2", "ps2"),
        ("God of War PS2", "ps2"),
        ("Crash Bandicoot PlayStation 1", "ps1"),
        ("Crash Bandicoot PS One", "ps1"),
        ("Crash Bandicoot PSX", "ps1"),
        ("Crash Bandicoot - PlayStation", None),
        ("Killzone PlayStation Vita", "ps_vita"),
        ("Killzone PS Vita", "ps_vita"),
        ("Patapon PSP", "psp"),
        ("Patapon PlayStation Portable", "psp"),
        ("Mario Kart 8 Nintendo Wii U", "wii_u"),
        ("Mario Kart (Wii)", "wii"),
        ("Wii Sports - Nintendo Wii", "wii"),
        ("Metroid Prime Nintendo GameCube", "gamecube"),
        ("Metroid Prime Game Cube", "gamecube"),
        ("GoldenEye Nintendo 64", "n64"),
        ("GoldenEye N64", "n64"),
        ("Super Metroid Super Nintendo Entertainment System", "snes"),
        ("Super Metroid Super NES", "snes"),
        ("Super Metroid SNES", "snes"),
        ("Metroid Nintendo Entertainment System", "nes"),
        ("Metroid NES", "nes"),
        ("Pokemon X Nintendo 3DS", "3ds"),
        ("Pokemon X 2DS", "3ds"),
        ("Nintendogs Nintendo DS", "ds"),
        ("Nintendogs", None),
        ("Metroid Fusion Game Boy Advance", "game_boy_advance"),
        ("Metroid Fusion GBA", "game_boy_advance"),
        ("Pokemon Crystal Game Boy Color", "game_boy_color"),
        ("Pokemon Crystal Gameboy Colour", "game_boy_color"),
        ("Tetris GameBoy", "game_boy"),
        ("Gears of War Xbox 360", "xbox_360"),
        ("Halo Original Xbox", "xbox"),
        ("Halo Xbox Classic", "xbox"),
        ("Halo Xbox", None),
        ("Shenmue Sega Dreamcast", "dreamcast"),
        ("Nights Sega Saturn", "saturn"),
        ("Saturn Bomberman", None),
        ("Sonic Sega Mega Drive", "mega_drive"),
        ("Sonic Megadrive", "mega_drive"),
        ("Sonic Sega Genesis", "mega_drive"),
        ("Genesis Noir", None),
        ("Alex Kidd Master System", "master_system"),
        ("Sonic Chaos Game Gear", "game_gear"),
        ("Doom", None),
        ("Spspy", None),
    ],
)
def test_text_platform(text, platform) -> None:
    assert b.text_platform(text) == platform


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
