"""The pure planner of the PSN sync.

``psn_client.py`` reads the PSN account of a person and gives plain dicts: the
play stats of each PS4 and PS5 title, the trophy sets, and the trophy set of each
title that the store did not link before. This module turns them into store
rows. It imports no Home Assistant code, so the unit tier and the mutation gate
check it.

The ``psn`` store section has 1 record for each person:
``{"synced_at": iso, "links": {title_id: {"game_id": id | None, "np_id": id | None}}}``.
A link with ``game_id`` None is a game that the admin deleted: the sync skips its
title. A link with no ``np_id`` key is a title that the sync did not check for
trophies yet. ``np_id`` None is a title with no trophies.

PSN wins: the play time, the last played date and the trophies of a row are the
PSN values. A row that the sync adds starts as ``playing``. The sync never
changes the play status of a row.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .activity import match_game
from .models import empty_progress

# The PSN category of a title, and its platform in the library.
PSN_CATEGORIES = {"ps4_game": "ps4", "ps5_native_game": "ps5"}
TROPHY_GRADES = ("bronze", "silver", "gold", "platinum")
# ``trophy_titles_for_title`` takes at most this number of title ids for 1 call.
TITLE_CHUNK = 5
# The fields of a progress row that the sync sets.
SYNC_FIELDS = ("playtime_minutes", "started_at", "last_played_at", "trophies")
_NEW_STATUS = "playing"


def clean_accounts(raw: Any) -> list[dict[str, str]]:
    """The PSN accounts of the options: 1 for each person, in order."""
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        person_id = item.get("person_id")
        if not isinstance(person_id, str) or not person_id or person_id in seen:
            continue
        seen.add(person_id)
        out.append(
            {"person_id": person_id, "online_id": str(item.get("online_id") or "")}
        )
    return out


def _date(value: Any) -> str | None:
    """The ``YYYY-MM-DD`` part of an ISO datetime, or None."""
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value).date().isoformat()
    except ValueError:
        return None


def title_row(raw: Any) -> dict[str, Any] | None:
    """A PSN title of the play stats, or None for a title that the sync skips.

    The sync skips a title with no id or name, and a title of a category that is
    not a PS4 or PS5 game, such as a media app.
    """
    if not isinstance(raw, dict):
        return None
    title_id = raw.get("title_id")
    name = str(raw.get("name") or "").strip()
    platform = PSN_CATEGORIES.get(str(raw.get("category") or ""))
    if not isinstance(title_id, str) or not title_id or not name or platform is None:
        return None
    seconds = raw.get("play_seconds")
    minutes = (
        int(seconds) // 60 if isinstance(seconds, int | float) and seconds > 0 else 0
    )
    return {
        "title_id": title_id,
        "name": name,
        "platform": platform,
        "minutes": minutes,
        "first_played": _date(raw.get("first_played")),
        "last_played": _date(raw.get("last_played")),
    }


def _grades(raw: Any) -> dict[str, int]:
    source = raw if isinstance(raw, dict) else {}
    out: dict[str, int] = {}
    for grade in TROPHY_GRADES:
        value = source.get(grade)
        out[grade] = value if isinstance(value, int) and value > 0 else 0
    return out


def trophy_row(raw: Any) -> dict[str, Any] | None:
    """The ``trophies`` value of a progress row, from 1 PSN trophy set."""
    if not isinstance(raw, dict):
        return None
    progress = raw.get("progress")
    return {
        "progress": min(max(progress, 0), 100) if isinstance(progress, int) else 0,
        "earned": _grades(raw.get("earned")),
        "defined": _grades(raw.get("defined")),
    }


def unchecked(titles: list[dict[str, Any]], links: dict[str, Any]) -> list[str]:
    """The title ids that the sync must check for a trophy set, in order."""
    return [
        t["title_id"]
        for t in titles
        if not isinstance(links.get(t["title_id"]), dict)
        or "np_id" not in links[t["title_id"]]
    ]


def chunks(items: list[str], size: int = TITLE_CHUNK) -> list[list[str]]:
    """*items* in lists of at most *size*."""
    return [items[i : i + size] for i in range(0, len(items), size)]


def add_trophy_links(
    links: dict[str, Any], checked: list[str], found: dict[str, str]
) -> dict[str, Any]:
    """*links* with the ``np_id`` of each checked title. A title not in *found*
    has no trophies."""
    out = {key: dict(value) for key, value in links.items() if isinstance(value, dict)}
    for title_id in checked:
        link = out.setdefault(title_id, {})
        link["np_id"] = found.get(title_id)
    return out


def linked_game(
    state: dict[str, Any], links: dict[str, Any], title: dict[str, Any]
) -> tuple[str | None, bool]:
    """``(game_id, skip)`` for a PSN title.

    ``skip`` is True for a title that the admin deleted. ``game_id`` None with
    ``skip`` False is a game to add. The link of the title comes first, then the
    sessions of the console listener and the title (:func:`activity.match_game`).
    """
    link = links.get(title["title_id"])
    if isinstance(link, dict) and "game_id" in link:
        game_id = link["game_id"]
        if game_id is None:
            return None, True
        if game_id in state["games"]:
            return str(game_id), False
    found = match_game(
        state, {"title_id": title["title_id"], "title": title["name"]}, "psn"
    )
    return found, False


def link_game(links: dict[str, Any], title_id: str, game_id: str) -> dict[str, Any]:
    """*links* with the game of a title. A known ``np_id`` stays."""
    out = {key: dict(value) for key, value in links.items() if isinstance(value, dict)}
    out.setdefault(title_id, {})["game_id"] = game_id
    return out


def forget_game(psn: dict[str, Any], game_id: str) -> bool:
    """Set ``game_id`` None on each link to *game_id*, so the sync skips it.

    Returns True when a link changed.
    """
    changed = False
    for record in psn.values():
        links = record.get("links") if isinstance(record, dict) else None
        for link in (links or {}).values():
            if isinstance(link, dict) and link.get("game_id") == game_id:
                link["game_id"] = None
                changed = True
    return changed


def sync_row(
    row: dict[str, Any] | None,
    title: dict[str, Any],
    trophies: dict[str, Any] | None,
    *,
    now: str,
) -> tuple[dict[str, Any], list[str]]:
    """Return ``(row, changed_fields)`` with the PSN values of *title*.

    The start date is the first played date when the row has none.
    """
    base = dict(row) if row else {**empty_progress(now=now), "play_status": _NEW_STATUS}
    updated = dict(base)
    updated["playtime_minutes"] = title["minutes"]
    if title["last_played"]:
        updated["last_played_at"] = title["last_played"]
    if not updated.get("started_at") and title["first_played"]:
        updated["started_at"] = title["first_played"]
    updated["trophies"] = trophies
    changed = [f for f in SYNC_FIELDS if updated.get(f) != base.get(f)]
    if row is None:
        changed.insert(0, "play_status")
    if changed:
        updated["updated_at"] = now
    return updated, changed


def plan_rows(
    state: dict[str, Any],
    person_id: str,
    titles: list[dict[str, Any]],
    trophy_sets: dict[str, Any],
    links: dict[str, Any],
    *,
    now: str,
) -> list[dict[str, Any]]:
    """The progress rows that change, as ``{game_id, platform, row, changed,
    previous}``. A title with no game in *links* is not in the plan."""
    rows = state["progress"].get(person_id) or {}
    plan: list[dict[str, Any]] = []
    done: set[tuple[str, str]] = set()
    for title in titles:
        link = links.get(title["title_id"]) or {}
        game_id = link.get("game_id")
        if game_id not in state["games"]:
            continue
        key = (str(game_id), title["platform"])
        if key in done:
            continue
        done.add(key)
        current = ((rows.get(game_id) or {}).get(title["platform"])) or None
        np_id = link.get("np_id")
        trophies = trophy_row(trophy_sets.get(np_id)) if np_id else None
        row, changed = sync_row(current, title, trophies, now=now)
        if changed:
            plan.append(
                {
                    "game_id": key[0],
                    "platform": key[1],
                    "row": row,
                    "changed": changed,
                    "previous": current["play_status"] if current else None,
                }
            )
    return plan
