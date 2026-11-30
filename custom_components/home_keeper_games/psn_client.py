"""The PSN client of the sync: the only module that calls PSNAWP.

Each function is blocking. The caller runs it in the executor. The NPSSO token
goes only to PSNAWP: no return value, error or log line has it. A PSNAWP error
becomes a :class:`LibraryError` with a translation key: ``psn_auth`` when PSN
does not accept the token, else ``psn_unavailable``.

:func:`fetch` reads the play stats of the PS4 and PS5 titles, all the trophy
sets, and the trophy set of each title in *unchecked*. The result has plain
values only, for the pure planner ``psn.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from .models import LibraryError
from .psn import chunks


def _run[T](work: Callable[[], T]) -> T:
    """Run *work* and turn each PSNAWP or network error into a LibraryError."""
    from psnawp_api.core.psnawp_exceptions import (
        PSNAWPAuthenticationError,
        PSNAWPError,
        PSNAWPInvalidTokenError,
        PSNAWPUnauthorizedError,
    )
    from requests import RequestException

    try:
        return work()
    except (
        PSNAWPAuthenticationError,
        PSNAWPInvalidTokenError,
        PSNAWPUnauthorizedError,
    ) as err:
        raise LibraryError("psn_auth") from err
    except (PSNAWPError, RequestException) as err:
        raise LibraryError("psn_unavailable") from err


def _client(npsso: str) -> Any:
    from psnawp_api import PSNAWP

    return PSNAWP(npsso).me()


def check_token(npsso: str) -> str:
    """Sign in with *npsso* and return the online ID of the account."""
    return _run(lambda: str(_client(npsso).online_id))


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


def _grades(value: Any) -> dict[str, int]:
    return {
        grade: int(getattr(value, grade, 0) or 0)
        for grade in ("bronze", "silver", "gold", "platinum")
    }


def _trophy_set(title: Any) -> dict[str, Any]:
    return {
        "progress": title.progress,
        "earned": _grades(title.earned_trophies),
        "defined": _grades(title.defined_trophies),
    }


def fetch(npsso: str, known: set[str]) -> dict[str, Any]:
    """The PSN data of the account of *npsso*.

    ``titles`` are the play stats. ``trophies`` maps each trophy set id to its
    values. ``found`` maps each title that was not in *known* and has trophies to
    its trophy set id, and ``checked`` lists those titles.
    """

    def work() -> dict[str, Any]:
        client = _client(npsso)
        titles = [
            {
                "title_id": t.title_id,
                "name": t.name,
                "category": getattr(t.category, "value", None),
                "play_seconds": (
                    int(t.play_duration.total_seconds()) if t.play_duration else 0
                ),
                "first_played": _iso(t.first_played_date_time),
                "last_played": _iso(t.last_played_date_time),
            }
            for t in client.title_stats()
        ]
        trophies = {
            t.np_communication_id: _trophy_set(t)
            for t in client.trophy_titles()
            if t.np_communication_id
        }
        checked = [
            t["title_id"]
            for t in titles
            if t["title_id"] and t["title_id"] not in known
        ]
        found: dict[str, str] = {}
        for part in chunks(checked):
            for t in client.trophy_titles_for_title(title_ids=part):
                if t.np_title_id and t.np_communication_id:
                    found[t.np_title_id] = t.np_communication_id
                    trophies.setdefault(t.np_communication_id, _trophy_set(t))
        return {
            "titles": titles,
            "trophies": trophies,
            "found": found,
            "checked": checked,
        }

    return _run(work)
