"""The pure part of the Nintendo play time.

A Nintendo console is a player sensor of the Nintendo Switch Parental Controls
integration (``sensor.*``, the used screen time of 1 player). The action
``nintendo_parental_controls.player_usage_report`` gives the apps that the
player used today, with the minutes of each. It gives no app id and no date.

``nintendo_listener.py`` calls the action and the store. This module reads the
reply. It imports no Home Assistant code.
"""

from __future__ import annotations

from typing import Any

from .models import MAX_SESSION_MINUTES, title_key

SOURCE = "nintendo"
SENSOR_PREFIX = "sensor."

#: The platforms that a Nintendo console can be, in the options form.
NINTENDO_PLATFORMS = ("switch2", "switch")

#: The integration and the action that give the play time of a player.
USAGE_DOMAIN = "nintendo_parental_controls"
USAGE_ACTION = "player_usage_report"


def usage_apps(reply: Any) -> list[dict[str, Any]]:
    """``[{title, minutes}]`` of the reply, 1 item for each title, in its order.

    An app with no name or with less than 1 minute is not played time. 2 apps
    with the same title add their minutes. The minutes of a day are at most 24
    hours.
    """
    apps = reply.get("apps") if isinstance(reply, dict) else None
    out: dict[str, dict[str, Any]] = {}
    for app in apps if isinstance(apps, list) else []:
        if not isinstance(app, dict):
            continue
        title = str(app.get("name") or "").strip()
        minutes = _minutes(app.get("playing_time"))
        key = title_key(title)
        if not key or minutes < 1:
            continue
        if key in out:
            out[key]["minutes"] = min(
                out[key]["minutes"] + minutes, MAX_SESSION_MINUTES
            )
        else:
            out[key] = {"title": title, "minutes": minutes}
    return list(out.values())


def _minutes(value: Any) -> int:
    """The whole minutes of *value*, or 0 for a value that is not a number."""
    if isinstance(value, bool):
        return 0
    try:
        minutes = int(float(value))
    except (TypeError, ValueError, OverflowError):
        return 0
    return max(0, min(minutes, MAX_SESSION_MINUTES))
