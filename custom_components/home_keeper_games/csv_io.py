"""Pure CSV import and export in the format of the integration.

Import has 2 steps:

1. ``parse(text)`` reads the CSV text into *import rows*: plain dicts with the
   keys of :func:`empty_row`.
2. ``apply_import(state, rows, ...)`` returns a new document, a summary and a
   result for each row. It changes no argument, so a dry run is the same call
   with the result thrown away.

With the cells of :func:`read_cells`, ``apply_import`` also updates the games and
the copies whose id is in the file (:func:`_plan_update`).

Export writes every game and copy field. The ``platform`` column is the
platform of the copy and of the progress on the row. ``rows_from_state`` makes
the rows, and ``write(rows)`` writes them, so ``parse(write(rows))`` gives the
rows back (a property test checks this).

This module imports no Home Assistant code.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date
from typing import Any

from .models import (
    COPY_FIELDS,
    DEFAULT_PLATFORM,
    FORMATS,
    PLATFORMS,
    PLAY_STATUSES,
    LibraryError,
    build_copy,
    build_game,
    build_wishlist,
    clean_barcode,
    clone,
    copy_field,
    empty_progress,
    find_shelf_by_path,
    location_path,
    title_key,
    update_copy,
    update_game,
)

LIBRARY_COLUMNS = (
    "game_id",
    "title",
    "summary",
    "genres",
    "release_date",
    "franchise",
    "igdb_id",
    "tags",
    "shared_notes",
    "copy_id",
    "platform",
    "format",
    "storefront",
    "region",
    "edition",
    "steelbook",
    "barcode",
    "condition",
    "acquired",
    "acquired_from",
    "price",
    "value",
    "copy_note",
    "location",
    "play_status",
    "rating",
    "playtime_minutes",
    "started_at",
    "completed_at",
    "last_played_at",
    "completion_count",
    "review",
    "wishlist",
    "wishlist_buy",
)
# The separator of a list in a library CSV cell, and of a location path.
LIST_SEP = "; "
PATH_SEP = " / "

# The copy fields of a library row, and their CSV column.
_COPY_COLUMNS = {
    "platform": "platform",
    "format": "format",
    "storefront": "storefront",
    "region": "region",
    "edition": "edition",
    "steelbook": "steelbook",
    "condition": "condition",
    "acquired": "acquired",
    "acquired_from": "acquired_from",
    "price": "price",
    "value": "value",
    "note": "copy_note",
}


def empty_row(line: int) -> dict[str, Any]:
    """An import row with every key."""
    return {
        "line": line,
        "game_id": None,
        "title": "",
        "summary": "",
        "genres": [],
        "release_date": "",
        "franchise": None,
        "igdb_id": None,
        "barcode": None,
        "tags": [],
        "shared_notes": "",
        "owned": 0,
        "copy": None,
        "location": [],
        "platform": None,
        "play_status": None,
        "wishlist": False,
        "wishlist_buy": False,
        "rating": None,
        "playtime_minutes": None,
        "started_at": None,
        "completed_at": None,
        "last_played_at": None,
        "completion_count": None,
        "review": "",
        "needs_details": True,
    }


# ── Cell readers ─────────────────────────────────────────────────────────────


# A spreadsheet app runs a cell that starts with 1 of these characters as a formula.
# The writer puts a ``'`` in front of such a cell, and the reader removes it. A text
# that has its own ``'`` there gets 1 more, so each text comes back as it was.
_FORMULA_RE = re.compile(r"'*[=+\-@\t\r]")


def _guard(value: str) -> str:
    """*value* as a cell that no spreadsheet app runs as a formula."""
    return f"'{value}" if _FORMULA_RE.match(value) else value


def _unguard(value: str) -> str:
    """The text of a cell that :func:`_guard` wrote."""
    if value.startswith("'") and _FORMULA_RE.match(value):
        return value[1:].strip()
    return value


def _cell(row: dict[str, Any], name: str) -> str:
    value = row.get(name)
    return _unguard(value.strip()) if isinstance(value, str) else ""


def _int(value: str) -> int | None:
    value = value.strip()
    if re.fullmatch(r"\d+", value):
        return int(value)
    return None


_DECIMAL_COMMA_RE = re.compile(r"\d+,\d{1,2}")


def _float(value: str) -> float | None:
    value = value.strip()
    if _DECIMAL_COMMA_RE.fullmatch(value):
        # A spreadsheet app writes 12,50 in many languages.
        value = value.replace(",", ".")
    try:
        number = float(value)
    except ValueError:
        return None
    return number if number == number and abs(number) != float("inf") else None


def _date(value: str) -> str | None:
    """``YYYY/MM/DD`` or ``YYYY-MM-DD`` to ``YYYY-MM-DD``."""
    value = value.strip().replace("/", "-")
    match = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", value)
    if not match:
        return None
    try:
        return date(
            int(match.group(1)), int(match.group(2)), int(match.group(3))
        ).isoformat()
    except ValueError:
        return None


def _split(value: str, sep: str = ",") -> list[str]:
    out: list[str] = []
    for part in value.split(sep):
        part = part.strip()
        if part and part not in out:
            out.append(part)
    return out


def _rating(value: str) -> int | None:
    number = _float(value)
    if number is None or number <= 0:
        return None
    return max(1, min(5, int(number + 0.5)))


def _reader(text: str) -> csv.DictReader[str]:
    if text.startswith("﻿"):
        text = text[1:]
    # A spreadsheet app writes ``;`` between the cells in many languages.
    head = text.split("\n", 1)[0].strip()
    names = [name.strip('"') for name in head.split(";")]
    delimiter = ";" if len(names) > 1 and "title" in names else ","
    return csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)


def _rows(text: str, required: str) -> list[dict[str, Any]]:
    try:
        reader = _reader(text)
        fields = reader.fieldnames or []
        if required not in fields:
            raise LibraryError("csv_unreadable", column=required)
        return list(reader)
    except csv.Error as err:
        raise LibraryError("csv_unreadable", column=required) from err


# ── Parsers ──────────────────────────────────────────────────────────────────


_RECORD_ID_RE = re.compile(r"[0-9a-f]{32}")


def _bool_cell(value: str) -> bool:
    return value.strip().casefold() in ("true", "yes", "1")


def _record_id(value: str) -> str | None:
    """*value* if it has the form of a record id (:func:`models.new_id`), else None.

    A cover file name starts with the game id, so an id from a file must not
    hold a path.
    """
    return value if _RECORD_ID_RE.fullmatch(value) else None


def parse_library(text: str) -> list[dict[str, Any]]:
    """Import rows from a library export: 1 row for each copy."""
    rows = []
    for index, raw in enumerate(_rows(text, "title"), start=1):
        row = empty_row(index)
        row["game_id"] = _record_id(_cell(raw, "game_id"))
        for field in ("title", "summary", "release_date", "shared_notes"):
            row[field] = _cell(raw, field)
        row["genres"] = _split(_cell(raw, "genres"), LIST_SEP.strip())
        row["tags"] = _split(_cell(raw, "tags"), LIST_SEP.strip())
        row["franchise"] = _cell(raw, "franchise") or None
        row["igdb_id"] = _int(_cell(raw, "igdb_id")) or None
        row["barcode"] = clean_barcode(_cell(raw, "barcode")) or None
        platform = _cell(raw, "platform")
        row["platform"] = platform if platform in PLATFORMS else None
        fmt = _cell(raw, "format")
        if fmt in FORMATS:
            copy: dict[str, Any] = {"id": _record_id(_cell(raw, "copy_id"))}
            copy["format"] = fmt
            copy["platform"] = platform or None
            for field in ("storefront", "region", "edition"):
                copy[field] = _cell(raw, field)
            copy["steelbook"] = _bool_cell(_cell(raw, "steelbook"))
            copy["condition"] = _cell(raw, "condition") or None
            copy["acquired"] = _date(_cell(raw, "acquired"))
            copy["acquired_from"] = _cell(raw, "acquired_from")
            copy["price"] = _money_cell(_cell(raw, "price"))
            copy["value"] = _money_cell(_cell(raw, "value"))
            copy["note"] = _cell(raw, "copy_note")
            row["copy"] = copy
            row["owned"] = 1
        location = _cell(raw, "location")
        row["location"] = location.split(PATH_SEP) if location else []
        status = _cell(raw, "play_status")
        row["play_status"] = status if status in PLAY_STATUSES else None
        if row["play_status"] is not None:
            row["rating"] = _rating(_cell(raw, "rating"))
            row["playtime_minutes"] = _int(_cell(raw, "playtime_minutes"))
            for field in _ROW_DATES:
                row[field] = _date(_cell(raw, field))
            row["completion_count"] = _int(_cell(raw, "completion_count"))
        row["review"] = _cell(raw, "review")
        row["wishlist"] = _bool_cell(_cell(raw, "wishlist"))
        row["wishlist_buy"] = _bool_cell(_cell(raw, "wishlist_buy"))
        row["needs_details"] = False
        rows.append(row)
    return rows


_ROW_DATES = ("started_at", "completed_at", "last_played_at")


def _money_cell(value: str) -> float | int | None:
    number = _float(value)
    if number is None or number < 0:
        return None
    return int(number) if number.is_integer() else number


def parse(text: str) -> list[dict[str, Any]]:
    """Import rows from CSV *text*."""
    return parse_library(text)


# ── Import ───────────────────────────────────────────────────────────────────


def read_cells(text: str) -> list[dict[str, str]]:
    """The text of each cell of CSV *text*, by column: 1 dict for each row.

    An update needs the text. The rows of :func:`parse` do not show the difference
    between an empty cell and a cell that the reader does not understand.
    """
    return [
        {column: _cell(raw, column) for column in LIBRARY_COLUMNS}
        for raw in _rows(text, "title")
    ]


# ── Updates ──────────────────────────────────────────────────────────────────

# A day and a month in front of a year, as a spreadsheet app writes a date.
_LOCAL_DATE_RE = re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})")
# A long number after a spreadsheet app made it short, such as 5.02629E+12.
_SHORT_NUMBER_RE = re.compile(r"\d([.,]\d+)?E\+\d+", re.IGNORECASE)
# What a text has in the place of a letter that was saved in another encoding.
_BROKEN_LETTER = "\ufffd"
# The most characters of a value in the list of changes and in an error.
_SHOWN = 100


def _unusable(column: str, value: str) -> LibraryError:
    return LibraryError("csv_cell_unusable", column=column, value=value[:_SHOWN])


def _cell_text(value: Any) -> str:
    """The text that the export writes for *value*, as :func:`_cell` reads it."""
    if isinstance(value, bool):
        return _bool_text(value)
    if isinstance(value, list):
        return LIST_SEP.join(value).strip()
    return _num(value).strip()


def _update_date(column: str, value: str, old: str | None) -> str:
    """The date of a cell as ``YYYY-MM-DD``.

    A spreadsheet app can write 2026-03-05 as 05/03/2026 or as 3/5/2026. If *old* is
    1 of the 2 readings, the date did not change. Else only a date with 1 reading
    is taken.
    """
    iso = _date(value)
    if iso:
        return iso
    match = _LOCAL_DATE_RE.fullmatch(value)
    if match:
        first, second, year = match.groups()
        found = {
            day
            for day in (
                _date(f"{year}-{second}-{first}"),
                _date(f"{year}-{first}-{second}"),
            )
            if day
        }
        if old in found:
            return str(old)
        if len(found) == 1:
            return found.pop()
    raise _unusable(column, value)


def _update_value(column: str, value: str, old: Any) -> Any:
    """The new value of a field from the text of its cell. *old* means no change."""
    if value == _cell_text(old):
        return old
    if _BROKEN_LETTER in value:
        raise _unusable(column, value)
    if column in ("genres", "tags"):
        return _split(value, LIST_SEP.strip())
    if column == "acquired" or (
        column == "release_date" and _LOCAL_DATE_RE.fullmatch(value)
    ):
        return _update_date(column, value, old)
    if column == "steelbook":
        if value.casefold() not in ("true", "yes", "1", "false", "no", "0"):
            raise _unusable(column, value)
        return _bool_cell(value)
    if column == "barcode":
        if _SHORT_NUMBER_RE.fullmatch(value):
            raise _unusable(column, value)
        # A spreadsheet app removes the zeros at the start of a number.
        return old if old and value == old.lstrip("0") else value
    if column in ("price", "value", "igdb_id"):
        number = _int(value) if column == "igdb_id" else _money_cell(value)
        if number is None:
            raise _unusable(column, value)
        return number
    return value


def _patch(
    columns: dict[str, str],
    cells: dict[str, str],
    before: dict[str, Any],
    current: dict[str, Any],
) -> dict[str, Any]:
    """The fields that *cells* change. *columns* maps a field to its column.

    A game has 1 row for each copy, and an admin can edit only 1 of them. So a cell
    with the value from *before* the import is no change. 2 rows with different new
    values are an error on the later row.
    """
    patch: dict[str, Any] = {}
    for field, column in columns.items():
        value = cells[column]
        if not value:
            continue
        new = _update_value(column, value, before[field])
        if new == before[field]:
            continue
        if current[field] not in (before[field], new):
            raise _unusable(column, value)
        patch[field] = new
    return patch


class _Update:
    """The planned update of the game and the copy of a row."""

    def __init__(self, game: dict[str, Any], copy: dict[str, Any] | None) -> None:
        self.game = game
        self.copy = copy
        # The platform that the copy had before the import. Its progress stays there.
        self.platform: str | None = None
        self.changes: list[dict[str, str]] = []

    def note(self, column: str, old: Any, new: Any) -> None:
        """Add a change to the list that the preview shows."""
        self.changes.append(
            {
                "field": column,
                "old": _cell_text(old)[:_SHOWN],
                "new": _cell_text(new)[:_SHOWN],
            }
        )


def _plan_update(
    state: dict[str, Any],
    new: dict[str, Any],
    cells: dict[str, str],
    game_id: str,
    barcodes: dict[str, str],
    now: str,
) -> _Update:
    """Plan the update of a row. It changes nothing, so an error leaves the row alone.

    *state* is the library before the import, and *new* has the rows so far.
    """
    current = new["games"][game_id]
    patch = _patch(
        {field: field for field in _ROW_GAME_FIELDS},
        cells,
        state["games"][game_id],
        current,
    )
    game, changed = update_game(current, patch, now=now)
    plan = _Update(game, None)
    for field in changed:
        plan.note(field, current[field], game[field])
    before = state["copies"].get(_record_id(cells["copy_id"]))
    if before is None:
        return plan
    if before["game_id"] != game_id:
        raise _unusable("copy_id", cells["copy_id"])
    plan.platform = before["platform"]
    current = new["copies"][before["id"]]
    patch = _patch({**_COPY_COLUMNS, "barcode": "barcode"}, cells, before, current)
    path = PATH_SEP.join(location_path(state, before["shelf_id"]))
    if cells["location"] not in ("", path.strip()):
        shelf = find_shelf_by_path(new, cells["location"].split(PATH_SEP))
        if shelf is None:
            raise _unusable("location", cells["location"])
        if patch.get("format", current["format"]) == "digital":
            raise LibraryError("digital_copy_no_shelf")
        patch["shelf_id"] = shelf
    copy, changed = update_copy(current, patch)
    if "barcode" in changed and barcodes.get(copy["barcode"], game_id) != game_id:
        raise LibraryError("duplicate_barcode", barcode=copy["barcode"])
    for field in changed:
        if field == "shelf_id":
            shelf_path = location_path(new, copy["shelf_id"])
            plan.note("location", path, PATH_SEP.join(shelf_path))
        else:
            plan.note(_COPY_COLUMNS.get(field, field), current[field], copy[field])
    if changed:
        plan.copy = copy
    return plan


def _check_progress_dates(
    row: dict[str, Any], cells: dict[str, str], old: dict[str, Any] | None
) -> None:
    """Read the dates of the progress of *row* as :func:`_update_date` does."""
    for field in _ROW_DATES:
        if cells[field]:
            row[field] = _update_date(field, cells[field], (old or {}).get(field))


class _Index:
    """The match keys of the games: id, the barcode of a copy, then title."""

    def __init__(self, games: dict[str, dict[str, Any]], copies: Any = ()) -> None:
        self.by_id: set[str] = set()
        self.barcode: dict[str, str] = {}
        self.title: dict[str, str] = {}
        for game in games.values():
            self.add(game)
        for copy in copies:
            self.add_barcode(copy.get("barcode"), copy.get("game_id"))

    def add_barcode(self, code: Any, game_id: Any) -> None:
        """Map the barcode of a copy to its game. The first copy wins."""
        if code and game_id:
            self.barcode.setdefault(str(code), str(game_id))

    def add(self, game: dict[str, Any]) -> None:
        self.by_id.add(game["id"])
        key = title_key(game["title"])
        if key:
            self.title.setdefault(key, game["id"])

    def match(self, row: dict[str, Any]) -> tuple[str | None, str]:
        """``(game_id, action)``: ``existing``, ``title_match`` or ``new``."""
        if row["game_id"] and row["game_id"] in self.by_id:
            return str(row["game_id"]), ACTION_EXISTING
        if row["barcode"] and row["barcode"] in self.barcode:
            return self.barcode[row["barcode"]], ACTION_EXISTING
        found = self.title.get(title_key(row["title"]))
        return found, ACTION_TITLE_MATCH if found else ACTION_NEW


# The game fields of an import row.
_ROW_GAME_FIELDS = (
    "title",
    "summary",
    "genres",
    "release_date",
    "franchise",
    "igdb_id",
    "tags",
    "shared_notes",
)


def _new_game(row: dict[str, Any], now: str) -> dict[str, Any]:
    data = {
        field: row[field]
        for field in _ROW_GAME_FIELDS
        if row.get(field) not in (None, "", [])
    }
    data["needs_details"] = bool(row.get("needs_details", True))
    game = build_game(data, now=now)
    if row.get("game_id"):
        game["id"] = str(row["game_id"])
    return game


ACTION_NEW = "new"
ACTION_EXISTING = "existing"
ACTION_TITLE_MATCH = "title_match"
ACTION_ERROR = "error"
COUNT_KEYS = (
    "rows",
    "backlog",
    "playing",
    "completed",
    "abandoned",
    "wishlist",
    "copies",
    "tags",
    "errors",
    "existing",
    "new",
    "title_match",
    "games_updated",
    "copies_updated",
)


def summary_of(counts: dict[str, int], kept: int) -> dict[str, int]:
    """The summary of the ``import_completed`` event, from the import counts."""
    return {
        "rows": counts["rows"],
        "games_added": counts["new"],
        "games_matched": counts["existing"] + counts["title_match"],
        "games_updated": counts["games_updated"],
        "copies_added": counts["copies"],
        "copies_updated": counts["copies_updated"],
        "progress_set": sum(counts[status] for status in PLAY_STATUSES),
        "progress_kept": kept,
        "wishlist_added": counts["wishlist"],
        "errors": counts["errors"],
    }


def apply_import(
    state: dict[str, Any],
    rows: list[dict[str, Any]],
    *,
    person_id: str,
    shelf_id: str | None,
    import_review: bool,
    replace_progress: bool,
    now: str,
    updates: list[dict[str, str]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Apply import rows to a copy of *state*.

    Return ``(new_state, counts, results)``. ``counts`` has the keys of
    :data:`COUNT_KEYS` and ``progress_kept``. Each result has ``line``, ``title``,
    ``barcode``, ``game_id``, ``action`` (``new``, ``existing``,
    ``title_match`` or ``error``) and ``changes``: the ``field``, ``old`` and
    ``new`` text of each updated field. An error result also has ``error`` (a
    translation key) and ``placeholders``.

    *updates* is the result of :func:`read_cells`. With it, a row with the id of a
    game in the library updates the game and its copy. An empty cell changes
    nothing, and no update removes a value.
    """
    new = clone(state)
    index = _Index(new["games"], new["copies"].values())
    progress = new["progress"].setdefault(person_id, {})
    copy_ids = set(new["copies"])
    owned_games = {c.get("game_id") for c in new["copies"].values()}
    progress_done: set[tuple[str, str]] = set()
    counts = dict.fromkeys(COUNT_KEYS, 0)
    counts["rows"] = len(rows)
    counts["progress_kept"] = 0
    results: list[dict[str, Any]] = []
    updated_games: set[str] = set()
    updated_copies: set[str] = set()
    for number, row in enumerate(rows):
        result: dict[str, Any] = {
            "line": row["line"],
            "title": row["title"],
            "barcode": row["barcode"],
            "game_id": None,
            "action": ACTION_NEW,
            "changes": [],
        }
        plan: _Update | None = None
        cells = updates[number] if updates is not None else None
        try:
            # Check the copy first, so a row with a bad copy changes no record.
            copy_data = row.get("copy") or {}
            for field in COPY_FIELDS:
                if copy_data.get(field) is not None:
                    copy_field(field, copy_data[field])
            game_id, action = index.match(row)
            if game_id is None:
                game = _new_game(row, now)
                new["games"][game["id"]] = game
                index.add(game)
                game_id = game["id"]
                if row["tags"]:
                    counts["tags"] += 1
            elif cells is not None and row["game_id"] in state["games"]:
                plan = _plan_update(state, new, cells, game_id, index.barcode, now)
            else:
                game = new["games"][game_id]
                extra = [t for t in row["tags"] if t not in game["tags"]]
                if extra:
                    game["tags"] = [*game["tags"], *extra]
                    counts["tags"] += 1
            owner = index.barcode.get(row["barcode"] or "")
            if row["copy"] is not None and owner not in (None, game_id):
                raise LibraryError("duplicate_barcode", barcode=row["barcode"])
            platform = row["platform"] or DEFAULT_PLATFORM
            if plan is not None:
                platform = plan.platform or platform
            stored = progress.get(game_id, {}).get(platform)
            sets_progress = (
                row["play_status"] and (game_id, platform) not in progress_done
            )
            writes = sets_progress and (replace_progress or not stored)
            if cells is not None and plan is not None and writes:
                _check_progress_dates(row, cells, stored)
            counts[action] += 1
            result["action"] = action
            result["game_id"] = game_id
            if plan is not None:
                result["changes"] = plan.changes
                if plan.game != new["games"][game_id]:
                    new["games"][game_id] = plan.game
                    updated_games.add(game_id)
                if plan.copy is not None:
                    new["copies"][plan.copy["id"]] = plan.copy
                    updated_copies.add(plan.copy["id"])
                    index.add_barcode(plan.copy["barcode"], game_id)
            if _import_copy(new, row, game_id, shelf_id, copy_ids, owned_games, now):
                counts["copies"] += 1
                index.add_barcode(row["barcode"], game_id)
            # A library file has 1 row for each copy. The first row of a game
            # and a platform sets the progress on that platform.
            if sets_progress:
                progress_done.add((game_id, platform))
                rows_of_game = progress.setdefault(game_id, {})
                if platform in rows_of_game and not replace_progress:
                    counts["progress_kept"] += 1
                else:
                    rows_of_game[platform] = _progress_row(row, import_review, now)
                    counts[row["play_status"]] += 1
            if (
                row["wishlist"]
                and game_id not in owned_games
                and not new["games"][game_id]["wishlist"]
            ):
                entry = build_wishlist(
                    person_id, buy=bool(row["wishlist_buy"]), now=now
                )
                new["games"][game_id]["wishlist"] = entry
                counts["wishlist"] += 1
        except LibraryError as err:
            result["action"] = ACTION_ERROR
            result["error"] = err.key
            result["placeholders"] = err.placeholders
            counts["errors"] += 1
        results.append(result)
    counts["games_updated"] = len(updated_games)
    counts["copies_updated"] = len(updated_copies)
    for game_id in [g for g, rows in progress.items() if not rows]:
        del progress[game_id]
    if not progress:
        new["progress"].pop(person_id, None)
    return new, counts, results


def _import_copy(
    new: dict[str, Any],
    row: dict[str, Any],
    game_id: str,
    shelf_id: str | None,
    copy_ids: set[str],
    owned_games: set[Any],
    now: str,
) -> bool:
    """Add the copy of a row, if the row has one and it is not in the library.

    A row with a copy id adds its copy unless a copy with that id exists. A row
    with no copy id adds 1 copy only to a game with no copy. Return whether a
    copy was added.
    """
    copy = row.get("copy")
    if copy is None:
        return False
    copy_id = copy.get("id")
    if copy_id is not None:
        if copy_id in copy_ids:
            return False
    elif game_id in owned_games:
        return False
    location = row.get("location") or []
    target = find_shelf_by_path(new, location) if location else None
    data = {k: v for k, v in copy.items() if k != "id" and v is not None}
    data["barcode"] = row.get("barcode")
    data["game_id"] = game_id
    data["shelf_id"] = target or (shelf_id if shelf_id in new["shelves"] else None)
    record = build_copy(data, now=now)
    if copy_id:
        record["id"] = str(copy_id)
    new["copies"][record["id"]] = record
    copy_ids.add(record["id"])
    owned_games.add(game_id)
    return True


def _progress_row(row: dict[str, Any], import_review: bool, now: str) -> dict[str, Any]:
    progress = empty_progress(now=now)
    progress["play_status"] = row["play_status"]
    for field in ("rating", "playtime_minutes", *_ROW_DATES):
        progress[field] = row.get(field)
    count = row["completion_count"]
    if count is None:
        count = 1 if row["play_status"] == "completed" else 0
    progress["completion_count"] = count
    if import_review:
        progress["review"] = row["review"]
    return progress


_ROW_PROGRESS_FIELDS = (
    "play_status",
    "rating",
    "playtime_minutes",
    *_ROW_DATES,
    "completion_count",
    "review",
)


def _set_row_progress(row: dict[str, Any], progress: dict[str, Any] | None) -> None:
    """Write a progress row into an export row."""
    if not progress:
        return
    for field in _ROW_PROGRESS_FIELDS:
        row[field] = progress.get(field)
    row["review"] = progress.get("review", "")


# ── Export ───────────────────────────────────────────────────────────────────


def rows_from_state(
    state: dict[str, Any], person_id: str | None
) -> list[dict[str, Any]]:
    """Import rows that describe the library, for :func:`write`.

    There is 1 row for each copy, and 1 row for a game with no copy. The first
    row of a platform has the progress of *person_id* on that platform. A
    platform with progress and no copy gets 1 more row with no copy. With no
    *person_id*, the rows have no progress.
    """
    copies: dict[str, list[dict[str, Any]]] = {}
    for copy in sorted(
        state["copies"].values(), key=lambda c: (str(c.get("created_at")), c["id"])
    ):
        copies.setdefault(copy["game_id"], []).append(copy)
    progress = state["progress"].get(person_id, {}) if person_id else {}
    rows: list[dict[str, Any]] = []
    games = sorted(
        state["games"].values(),
        key=lambda b: (b["title"].casefold(), b["id"]),
    )
    for game in games:
        base = empty_row(len(rows) + 1)
        for field in (*_ROW_GAME_FIELDS, "needs_details"):
            base[field] = clone(game[field])
        base["game_id"] = game["id"]
        wish = game["wishlist"]
        if wish and (person_id is None or wish.get("person_id") == person_id):
            base["wishlist"] = True
            base["wishlist_buy"] = bool(wish.get("buy"))
        game_copies = copies.get(game["id"], [])
        base["owned"] = len(game_copies)
        left = dict(progress.get(game["id"]) or {})
        if not game_copies and not left:
            rows.append(base)
            continue
        for copy in game_copies:
            row = clone(base)
            row["line"] = len(rows) + 1
            row["copy"] = {
                "id": copy["id"],
                **{field: copy.get(field) for field in _COPY_COLUMNS},
            }
            row["platform"] = copy.get("platform")
            _set_row_progress(row, left.pop(str(copy.get("platform")), None))
            row["barcode"] = copy.get("barcode")
            row["location"] = location_path(state, copy.get("shelf_id"))
            rows.append(row)
        for platform in sorted(left):
            row = clone(base)
            row["line"] = len(rows) + 1
            row["platform"] = platform
            _set_row_progress(row, left[platform])
            rows.append(row)
    return rows


def _write_cells(fieldnames: tuple[str, ...], cells: list[dict[str, str]]) -> str:
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=fieldnames, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(
        {name: _guard(value) for name, value in row.items()} for row in cells
    )
    return out.getvalue()


def _num(value: Any) -> str:
    return "" if value is None else str(value)


def _bool_text(value: Any) -> str:
    return "true" if value else "false"


def _library_cells(row: dict[str, Any]) -> dict[str, str]:
    copy = row["copy"] or {}
    return {
        "game_id": row["game_id"] or "",
        "title": row["title"],
        "summary": row["summary"],
        "genres": LIST_SEP.join(row["genres"] or []),
        "release_date": row["release_date"],
        "franchise": row["franchise"] or "",
        "igdb_id": _num(row["igdb_id"]),
        "tags": LIST_SEP.join(row["tags"] or []),
        "shared_notes": row["shared_notes"],
        "copy_id": copy.get("id") or "",
        "platform": copy.get("platform") or row["platform"] or "",
        "format": copy.get("format") or "",
        "storefront": copy.get("storefront") or "",
        "region": copy.get("region") or "",
        "edition": copy.get("edition") or "",
        "steelbook": _bool_text(copy.get("steelbook")) if copy else "",
        "barcode": row["barcode"] or "",
        "condition": copy.get("condition") or "",
        "acquired": copy.get("acquired") or "",
        "acquired_from": copy.get("acquired_from") or "",
        "price": _num(copy.get("price")),
        "value": _num(copy.get("value")),
        "copy_note": copy.get("note") or "",
        "location": PATH_SEP.join(row["location"] or []),
        "play_status": row["play_status"] or "",
        "rating": _num(row["rating"]),
        "playtime_minutes": _num(row["playtime_minutes"]),
        "started_at": row["started_at"] or "",
        "completed_at": row["completed_at"] or "",
        "last_played_at": row["last_played_at"] or "",
        "completion_count": _num(row["completion_count"]),
        "review": row["review"],
        "wishlist": _bool_text(row["wishlist"]),
        "wishlist_buy": _bool_text(row["wishlist_buy"]),
    }


def write(rows: list[dict[str, Any]]) -> str:
    """CSV text for import rows."""
    return _write_cells(LIBRARY_COLUMNS, [_library_cells(r) for r in rows])


def export(state: dict[str, Any], person_id: str | None) -> str:
    """CSV text of the library."""
    return write(rows_from_state(state, person_id))


def export_filename(today: str) -> str:
    """The file name of an export, such as ``games-2026-10-05.csv``."""
    return f"games-{today}.csv"


__all__ = [
    "LIBRARY_COLUMNS",
    "apply_import",
    "empty_row",
    "export",
    "export_filename",
    "parse",
    "parse_library",
    "read_cells",
    "rows_from_state",
    "write",
]
