"""Pure read projections: what a caller can read, and the derived counts.

An admin reads the full document. A non-admin reads a projection:

* A copy has no ``price``, ``value`` or ``acquired_from``.
* A loan has no ``party``.
* The progress rows of another person show only if that person shares the
  progress (``share_progress``), and never with ``review``.
* A person setting of another person has no ``wishlist_todo``.
* The play sessions of another person show only if that person shares the
  progress.

A reply never leaks: each read surface goes through :func:`project_state` or
:func:`project_game`. The sensors use the stats functions at the end.

This module imports no Home Assistant code.
"""

from __future__ import annotations

from typing import Any

from .const import COVER_URL_PREFIX
from .models import (
    clone,
    is_open,
    is_overdue,
    location_path,
    person_settings,
    sessions_of,
)

PRIVATE_COPY_FIELDS = ("price", "value", "acquired_from")
# The note can name the party, so it is as private as the party.
PRIVATE_LOAN_FIELDS = ("party", "note")
PRIVATE_PROGRESS_FIELDS = ("review",)
PRIVATE_PERSON_FIELDS = ("wishlist_todo",)
# The to-do item of a wishlist entry names the ``wishlist_todo`` of its person.
PRIVATE_WISHLIST_FIELDS = ("todo_entity", "todo_uid")


def project_export(data: dict[str, Any], *, is_admin: bool) -> dict[str, Any]:
    """The library section of an export as the viewer reads it.

    ``export_data`` is admin-only, so an admin reads the full section. For a
    non-admin viewer the private fields are gone, as in :func:`project_state`.
    """
    out = {key: clone(value) for key, value in data.items()}
    if is_admin:
        return out
    for copy in out.get("copies", []):
        for name in PRIVATE_COPY_FIELDS:
            copy.pop(name, None)
    for loan in out.get("loans", []):
        for name in PRIVATE_LOAN_FIELDS:
            loan.pop(name, None)
    for entry in out.get("progress", []):
        for row in entry.get("games", []):
            for name in PRIVATE_PROGRESS_FIELDS:
                row.pop(name, None)
    for person in out.get("people", []):
        for name in (*PRIVATE_PERSON_FIELDS, "wishlist_todo_name"):
            person.pop(name, None)
    return out


def cover_url(game: dict[str, Any]) -> str | None:
    """The cover path of a game, or None if it has no stored cover file.

    The ``v`` query is the version token in the file name, so a new cover gets a
    new URL and the browser cache does not show the old one.
    """
    cover = game.get("cover") or {}
    file = cover.get("file")
    if cover.get("kind", "none") == "none" or not isinstance(file, str) or not file:
        return None
    token = file.rsplit(".", 1)[0].rsplit("-", 1)[-1]
    return f"{COVER_URL_PREFIX}/{game['id']}?v={token}"


def visible_progress(
    state: dict[str, Any],
    game_id: str,
    *,
    viewer: str | None,
    is_admin: bool,
) -> dict[str, dict[str, dict[str, Any]]]:
    """The progress rows of a game that the viewer can read.

    The map is by person id, then by platform.
    """
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for person_id, games in state["progress"].items():
        rows = games.get(game_id) if isinstance(games, dict) else None
        if not isinstance(rows, dict) or not rows:
            continue
        if is_admin or person_id == viewer:
            out[person_id] = {platform: dict(row) for platform, row in rows.items()}
            continue
        if not person_settings(state["people"], person_id)["share_progress"]:
            continue
        out[person_id] = {
            platform: {k: v for k, v in row.items() if k not in PRIVATE_PROGRESS_FIELDS}
            for platform, row in rows.items()
        }
    return out


def visible_sessions(
    state: dict[str, Any],
    *,
    viewer: str | None,
    is_admin: bool,
    game_id: str | None = None,
    person_id: str | None = None,
    limit: int,
) -> list[dict[str, Any]]:
    """The play sessions that the viewer can read, the newest first.

    A session is progress data: a non-admin reads their own sessions and the
    sessions of a person who shares the progress, as in :func:`visible_progress`.
    """
    out: list[dict[str, Any]] = []
    for session in sessions_of(state, game_id=game_id, person_id=person_id):
        owner = session.get("person_id")
        if not (
            is_admin
            or owner == viewer
            or person_settings(state["people"], str(owner))["share_progress"]
        ):
            continue
        game = state["games"].get(session.get("game_id")) or {}
        out.append({**clone(session), "title": game.get("title", "")})
        if len(out) >= limit:
            break
    return out


def project_copy(copy: dict[str, Any], *, is_admin: bool) -> dict[str, Any]:
    """A copy as the viewer reads it."""
    out = dict(copy)
    if not is_admin:
        for field in PRIVATE_COPY_FIELDS:
            out.pop(field, None)
    return out


def project_loan(loan: dict[str, Any], *, is_admin: bool) -> dict[str, Any]:
    """A loan as the viewer reads it."""
    out = dict(loan)
    if not is_admin:
        for field in PRIVATE_LOAN_FIELDS:
            out.pop(field, None)
    return out


def project_game(
    state: dict[str, Any],
    game: dict[str, Any],
    *,
    viewer: str | None,
    is_admin: bool,
    copy_count: int | None = None,
) -> dict[str, Any]:
    """A game with its visible ``progress``, ``owned`` and ``cover_url``."""
    out = dict(game)
    if copy_count is None:
        copy_count = sum(
            1 for c in state["copies"].values() if c.get("game_id") == game["id"]
        )
    out["owned"] = copy_count > 0
    out["copy_count"] = copy_count
    out["cover_url"] = cover_url(game)
    out["progress"] = visible_progress(
        state, game["id"], viewer=viewer, is_admin=is_admin
    )
    wishlist = game.get("wishlist")
    if wishlist and not is_admin and wishlist.get("person_id") != viewer:
        out["wishlist"] = {
            k: v for k, v in wishlist.items() if k not in PRIVATE_WISHLIST_FIELDS
        }
    return out


def _sorted(records: dict[str, Any], *keys: str) -> list[dict[str, Any]]:
    def sort_key(record: dict[str, Any]) -> tuple[Any, ...]:
        fields = [str(record.get(k, "")) for k in keys]
        return (*fields, int(record.get("order", 0) or 0), record["id"])

    return sorted((dict(r) for r in records.values()), key=sort_key)


def _by_order(records: dict[str, Any], parent: str | None) -> list[dict[str, Any]]:
    return sorted(
        (dict(r) for r in records.values()),
        key=lambda r: (
            str(r.get(parent, "")) if parent else "",
            int(r.get("order", 0) or 0),
            str(r.get("name", "")).casefold(),
            r["id"],
        ),
    )


def project_people(
    state: dict[str, Any],
    persons: list[dict[str, Any]],
    *,
    viewer: str | None,
    is_admin: bool,
) -> list[dict[str, Any]]:
    """The people of Home Assistant with their library settings.

    *persons* holds ``{person_id, name, entity_id, user_id}`` for each Home
    Assistant person.
    """
    out = []
    for person in persons:
        settings = person_settings(state["people"], person["person_id"])
        row = {
            "person_id": person["person_id"],
            "name": person.get("name", ""),
            "entity_id": person.get("entity_id"),
            **settings,
        }
        if not is_admin and person["person_id"] != viewer:
            for field in PRIVATE_PERSON_FIELDS:
                row.pop(field, None)
        out.append(row)
    return out


def project_state(
    state: dict[str, Any],
    *,
    persons: list[dict[str, Any]],
    viewer: str | None,
    is_admin: bool,
    viewer_name: str | None = None,
    currency: str,
    tab: bool,
    revision: int,
    igdb: bool = False,
) -> dict[str, Any]:
    """The reply of ``home_keeper_games/get_state`` for the viewer.

    ``igdb`` tells the tab if the IGDB keys are set. The keys never go out.
    """
    counts = {game_id: len(rows) for game_id, rows in copies_by_game(state).items()}
    games = [
        project_game(
            state,
            game,
            viewer=viewer,
            is_admin=is_admin,
            copy_count=counts.get(game["id"], 0),
        )
        for game in state["games"].values()
    ]
    games.sort(key=lambda b: (b["title"].casefold(), b["id"]))
    reply: dict[str, Any] = {
        "revision": revision,
        "rooms": _by_order(state["rooms"], None),
        "units": _by_order(state["units"], "room_id"),
        "shelves": _by_order(state["shelves"], "unit_id"),
        "games": games,
        "copies": [
            project_copy(c, is_admin=is_admin)
            for c in _sorted(state["copies"], "game_id", "created_at")
        ],
        "loans": [
            project_loan(loan, is_admin=is_admin)
            for loan in _sorted(state["loans"], "started")
        ],
        "people": {
            row["person_id"]: row
            for row in project_people(state, persons, viewer=viewer, is_admin=is_admin)
        },
        "me": {"person_id": viewer, "name": viewer_name, "is_admin": is_admin},
        "currency": currency,
        "home_keeper": {"tab": tab},
        "igdb": igdb,
    }
    return reply


def copies_by_game(state: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The copies of each game, by game id."""
    index: dict[str, list[dict[str, Any]]] = {}
    for copy in state["copies"].values():
        index.setdefault(copy.get("game_id", ""), []).append(copy)
    return index


def game_matches(
    state: dict[str, Any],
    game: dict[str, Any],
    filters: dict[str, Any],
    copies_index: dict[str, list[dict[str, Any]]] | None = None,
) -> bool:
    """Whether a game passes the ``list_games`` filters.

    ``query`` searches the title, the franchise, the genres, the tags and the
    barcodes of the copies. ``shelf_id`` and ``room_id`` match a copy location.
    ``owned`` keeps games with or without copies. ``play_status`` with
    ``person_id`` matches the play status of the person on any platform.
    """
    if copies_index is None:
        copies_index = copies_by_game(state)
    copies = copies_index.get(game["id"], [])
    query = str(filters.get("query") or "").strip().casefold()
    if query:
        parts = [
            game["title"],
            game["franchise"],
            *game["genres"],
            *game["tags"],
            *(c.get("barcode") for c in copies),
        ]
        haystack = " ".join(str(p) for p in parts if p).casefold()
        if query not in haystack:
            return False
    owned = filters.get("owned")
    if owned is not None and bool(copies) != owned:
        return False
    shelf_id = filters.get("shelf_id")
    if shelf_id and not any(c.get("shelf_id") == shelf_id for c in copies):
        return False
    room_id = filters.get("room_id")
    if room_id:
        rooms = set()
        for copy in copies:
            shelf = state["shelves"].get(copy.get("shelf_id") or "") or {}
            unit = state["units"].get(shelf.get("unit_id") or "") or {}
            rooms.add(unit.get("room_id"))
        if room_id not in rooms:
            return False
    status = filters.get("play_status")
    if status:
        person_id = filters.get("person_id")
        rows = (state["progress"].get(person_id) or {}).get(game["id"]) or {}
        if not any(row.get("play_status") == status for row in rows.values()):
            return False
    return True


def list_games(
    state: dict[str, Any],
    filters: dict[str, Any],
    *,
    viewer: str | None,
    is_admin: bool,
) -> list[dict[str, Any]]:
    """The projected games that pass *filters*, sorted by title."""
    limit = int(filters.get("limit") or 0)
    index = copies_by_game(state)
    rows = [
        project_game(
            state,
            game,
            viewer=viewer,
            is_admin=is_admin,
            copy_count=len(index.get(game["id"], [])),
        )
        for game in sorted(
            state["games"].values(),
            key=lambda b: (b["title"].casefold(), b["id"]),
        )
        if game_matches(state, game, filters, index)
    ]
    return rows[:limit] if limit > 0 else rows


def game_detail(
    state: dict[str, Any],
    game_id: str,
    *,
    viewer: str | None,
    is_admin: bool,
) -> dict[str, Any] | None:
    """A game with its copies (each with a location path) and its loans."""
    game = state["games"].get(game_id)
    if game is None:
        return None
    out = project_game(state, game, viewer=viewer, is_admin=is_admin)
    copies = []
    for copy in state["copies"].values():
        if copy.get("game_id") != game_id:
            continue
        row = project_copy(copy, is_admin=is_admin)
        row["location"] = location_path(state, copy.get("shelf_id"))
        copies.append(row)
    copies.sort(key=lambda c: (str(c.get("created_at", "")), c["id"]))
    out["copies"] = copies
    out["loans"] = [
        project_loan(loan, is_admin=is_admin)
        for loan in sorted(
            (lo for lo in state["loans"].values() if lo.get("game_id") == game_id),
            key=lambda lo: (str(lo.get("started", "")), lo["id"]),
        )
    ]
    return out


# ── Stats for the sensors ────────────────────────────────────────────────────


def _rows_of(
    state: dict[str, Any], person_id: str, play_status: str
) -> list[tuple[str, str, dict[str, Any]]]:
    """``(game_id, platform, row)`` for each row with *play_status*."""
    out = []
    for game_id, rows in (state["progress"].get(person_id) or {}).items():
        if game_id not in state["games"]:
            continue
        for platform, row in rows.items():
            if row.get("play_status") == play_status:
                out.append((game_id, platform, row))
    return out


def games_completed_in_year(state: dict[str, Any], person_id: str, year: int) -> int:
    """The number of games that the person completed in *year*, on any platform."""
    return len(
        {
            game_id
            for game_id, _, row in _rows_of(state, person_id, "completed")
            if str(row.get("completed_at") or "").startswith(f"{year:04d}-")
        }
    )


def playing_now(state: dict[str, Any], person_id: str) -> list[str]:
    """The titles that the person plays now, the last change first."""
    latest: dict[str, str] = {}
    for game_id, _, row in _rows_of(state, person_id, "playing"):
        stamp = str(row.get("updated_at") or "")
        latest[game_id] = max(stamp, latest.get(game_id, ""))
    order = sorted(
        ((stamp, game_id) for game_id, stamp in latest.items()), reverse=True
    )
    return [str(state["games"][game_id].get("title", "")) for _, game_id in order]


def backlog(state: dict[str, Any], person_id: str) -> list[tuple[dict[str, Any], str]]:
    """``(game, platform)`` for each backlog row of the person, oldest first."""
    rows = sorted(
        (str(row.get("updated_at") or ""), game_id, platform)
        for game_id, platform, row in _rows_of(state, person_id, "backlog")
    )
    return [(state["games"][game_id], platform) for _, game_id, platform in rows]


def owned_game_count(state: dict[str, Any]) -> int:
    """The number of games with 1 copy or more."""
    return len({c.get("game_id") for c in state["copies"].values()})


def loans_out_count(state: dict[str, Any]) -> int:
    """The number of open loans that lend a copy out."""
    return sum(
        1
        for loan in state["loans"].values()
        if loan.get("direction") == "out" and is_open(loan)
    )


def loans_overdue_count(state: dict[str, Any], today: str) -> int:
    """The number of open loans with a due date before *today*."""
    return sum(1 for loan in state["loans"].values() if is_overdue(loan, today))
