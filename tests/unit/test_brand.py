"""The icon files have the sizes of Home Assistant, and no symbol shows a book."""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_PACKAGE = _ROOT / "custom_components" / "home_keeper_games"


@pytest.mark.parametrize(
    ("name", "size"), [("icon.png", 256), ("icon@2x.png", 512), ("logo.png", 512)]
)
def test_the_icon_files_have_the_right_size(name: str, size: int) -> None:
    data = (_PACKAGE / "brand" / name).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (size, size)
    # Color type 6 is RGBA, so the corners can be transparent.
    assert data[25] == 6


def test_no_symbol_shows_a_book() -> None:
    found = [
        p.name for p in _PACKAGE.glob("*.py") if "mdi:book" in p.read_text("utf-8")
    ]
    assert found == []
