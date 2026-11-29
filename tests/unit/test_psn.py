"""Unit tests for the PSN sync planner."""

from __future__ import annotations

import ex.models as m
import ex.psn as p

NOW = "2026-11-29T10:00:00+00:00"
ZELDA, CELESTE = "g-zelda", "g-celeste"


def _title(**data) -> dict:
    raw = {
        "title_id": "PPSA01",
        "name": "Celeste",
        "category": "ps5_native_game",
        "play_seconds": 3 * 3600 + 59,
        "first_played": "2026-10-01T20:00:00+00:00",
        "last_played": "2026-11-28T21:30:00+00:00",
        **data,
    }
    return raw


def _state(**sections) -> dict:
    state = m.empty_state()
    state["games"] = {
        CELESTE: {"id": CELESTE, "title": "Celeste", "created_at": "1"},
        ZELDA: {"id": ZELDA, "title": "Zelda", "created_at": "2"},
    }
    state.update(sections)
    return state


TROPHY_SET = {
    "progress": 40,
    "earned": {"bronze": 10, "silver": 2, "gold": 1, "platinum": 0},
    "defined": {"bronze": 30, "silver": 8, "gold": 3, "platinum": 1},
}


# ── Accounts and rows ────────────────────────────────────────────────────────


def test_clean_accounts_keeps_1_account_for_each_person() -> None:
    raw = [
        {"person_id": "alex", "online_id": "AlexPlays"},
        {"person_id": "alex", "online_id": "Other"},
        {"person_id": "", "online_id": "Nobody"},
        {"person_id": 5},
        "not an account",
        {"person_id": "sam"},
    ]
    assert p.clean_accounts(raw) == [
        {"person_id": "alex", "online_id": "AlexPlays"},
        {"person_id": "sam", "online_id": ""},
    ]
    assert p.clean_accounts(None) == []
    assert p.clean_accounts({"person_id": "alex"}) == []


def test_title_row_has_the_minutes_dates_and_platform() -> None:
    assert p.title_row(_title()) == {
        "title_id": "PPSA01",
        "name": "Celeste",
        "platform": "ps5",
        "minutes": 180,
        "first_played": "2026-10-01",
        "last_played": "2026-11-28",
    }
    row = p.title_row(_title(category="ps4_game", name="  Celeste  "))
    assert row is not None
    assert row["platform"] == "ps4"
    assert row["name"] == "Celeste"


def test_title_row_with_no_play_time_or_dates() -> None:
    row = p.title_row(
        _title(play_seconds=None, first_played="", last_played="not a date")
    )
    assert row is not None
    assert row["minutes"] == 0
    assert row["first_played"] is None
    assert row["last_played"] is None
    assert p.title_row(_title(play_seconds=-60))["minutes"] == 0  # type: ignore[index]
    assert p.title_row(_title(play_seconds=59))["minutes"] == 0  # type: ignore[index]
    assert p.title_row(_title(play_seconds=60.5))["minutes"] == 1  # type: ignore[index]
    assert p.title_row(_title(first_played=5))["first_played"] is None  # type: ignore[index]


def test_title_row_skips_a_title_that_is_not_a_game() -> None:
    assert p.title_row(_title(category="unknown")) is None
    assert p.title_row(_title(category=None)) is None
    assert p.title_row(_title(title_id="")) is None
    assert p.title_row(_title(title_id=7)) is None
    assert p.title_row(_title(name="  ")) is None
    assert p.title_row(_title(name=None)) is None
    assert p.title_row("PPSA01") is None


def test_trophy_row_clamps_and_cleans() -> None:
    assert p.trophy_row(TROPHY_SET) == TROPHY_SET
    row = p.trophy_row({"progress": 140, "earned": {"bronze": -1, "gold": "2"}})
    assert row == {
        "progress": 100,
        "earned": {"bronze": 0, "silver": 0, "gold": 0, "platinum": 0},
        "defined": {"bronze": 0, "silver": 0, "gold": 0, "platinum": 0},
    }
    assert p.trophy_row({"progress": -5})["progress"] == 0  # type: ignore[index]
    assert p.trophy_row({"progress": "40"})["progress"] == 0  # type: ignore[index]
    assert p.trophy_row({"progress": 0})["progress"] == 0  # type: ignore[index]
    assert p.trophy_row({"progress": 100})["progress"] == 100  # type: ignore[index]
    assert p.trophy_row({"earned": {"bronze": 1}})["earned"]["bronze"] == 1  # type: ignore[index]
    assert p.trophy_row(None) is None


# ── Links ────────────────────────────────────────────────────────────────────


def test_unchecked_lists_the_titles_with_no_trophy_check() -> None:
    titles = [{"title_id": "A"}, {"title_id": "B"}, {"title_id": "C"}]
    links = {"A": {"np_id": None}, "B": {"game_id": CELESTE}, "C": "bad"}
    assert p.unchecked(titles, links) == ["B", "C"]


def test_chunks_of_5() -> None:
    items = [str(i) for i in range(11)]
    assert p.chunks(items) == [items[0:5], items[5:10], items[10:]]
    assert p.chunks([]) == []
    assert p.chunks(items, 4)[0] == items[0:4]


def test_add_trophy_links_sets_the_set_or_none() -> None:
    links = {"A": {"game_id": CELESTE}, "Z": "bad"}
    out = p.add_trophy_links(links, ["A", "B"], {"A": "NPWR1"})
    assert out == {
        "A": {"game_id": CELESTE, "np_id": "NPWR1"},
        "B": {"np_id": None},
    }
    assert links == {"A": {"game_id": CELESTE}, "Z": "bad"}


def test_linked_game_uses_the_link_first() -> None:
    state = _state()
    title = p.title_row(_title(name="A new name"))
    assert p.linked_game(state, {"PPSA01": {"game_id": ZELDA}}, title) == (
        ZELDA,
        False,
    )


def test_linked_game_skips_a_deleted_game() -> None:
    state = _state()
    title = p.title_row(_title())
    assert p.linked_game(state, {"PPSA01": {"game_id": None}}, title) == (None, True)


def test_linked_game_falls_back_to_the_title() -> None:
    state = _state()
    title = p.title_row(_title())
    # A link to a game that is gone, or no link: the title matches.
    assert p.linked_game(state, {"PPSA01": {"game_id": "gone"}}, title) == (
        CELESTE,
        False,
    )
    assert p.linked_game(state, {"PPSA01": {"np_id": None}}, title) == (
        CELESTE,
        False,
    )
    other = p.title_row(_title(name="Hades"))
    assert p.linked_game(state, {}, other) == (None, False)


def test_linked_game_uses_a_console_session_of_the_title_id() -> None:
    session = {
        "id": "s1",
        "game_id": ZELDA,
        "source": "psn",
        "external_id": "PPSA01",
        "created_at": "x",
    }
    state = _state(sessions={"s1": session})
    title = p.title_row(_title())
    assert p.linked_game(state, {}, title) == (ZELDA, False)


def test_link_game_keeps_the_trophy_set() -> None:
    links = {"A": {"np_id": "NPWR1"}, "Z": "bad"}
    assert p.link_game(links, "A", CELESTE) == {
        "A": {"np_id": "NPWR1", "game_id": CELESTE}
    }
    assert p.link_game({}, "B", ZELDA) == {"B": {"game_id": ZELDA}}
    assert links["A"] == {"np_id": "NPWR1"}


def test_forget_game_clears_each_link_to_the_game() -> None:
    psn = {
        "alex": {"links": {"A": {"game_id": CELESTE}, "B": {"game_id": ZELDA}}},
        "sam": {"links": {"C": {"game_id": CELESTE}, "D": "bad"}},
        "jo": "bad",
        "kim": {},
    }
    assert p.forget_game(psn, CELESTE) is True
    assert psn["alex"]["links"] == {"A": {"game_id": None}, "B": {"game_id": ZELDA}}
    assert psn["sam"]["links"]["C"] == {"game_id": None}
    assert p.forget_game(psn, CELESTE) is False


# ── Rows ─────────────────────────────────────────────────────────────────────


def test_sync_row_makes_a_playing_row() -> None:
    title = p.title_row(_title())
    trophies = p.trophy_row(TROPHY_SET)
    row, changed = p.sync_row(None, title, trophies, now=NOW)
    assert row == {
        **m.empty_progress(now=NOW),
        "play_status": "playing",
        "playtime_minutes": 180,
        "started_at": "2026-10-01",
        "last_played_at": "2026-11-28",
        "trophies": trophies,
    }
    assert changed == [
        "play_status",
        "playtime_minutes",
        "started_at",
        "last_played_at",
        "trophies",
    ]


def test_sync_row_psn_wins_and_keeps_the_rest() -> None:
    current = {
        **m.empty_progress(now="old"),
        "play_status": "completed",
        "playtime_minutes": 999,
        "started_at": "2025-01-01",
        "last_played_at": "2026-12-01",
        "rating": 5,
    }
    title = p.title_row(_title())
    row, changed = p.sync_row(current, title, None, now=NOW)
    assert row["play_status"] == "completed"
    assert row["playtime_minutes"] == 180
    assert row["started_at"] == "2025-01-01"
    assert row["last_played_at"] == "2026-11-28"
    assert row["rating"] == 5
    assert row["trophies"] is None
    assert row["updated_at"] == NOW
    assert changed == ["playtime_minutes", "last_played_at"]
    assert current["playtime_minutes"] == 999


def test_sync_row_with_no_change_keeps_the_stamp() -> None:
    title = p.title_row(_title())
    first, _ = p.sync_row(None, title, None, now="t1")
    row, changed = p.sync_row(first, title, None, now="t2")
    assert changed == []
    assert row["updated_at"] == "t1"


def test_sync_row_with_no_dates_keeps_the_dates() -> None:
    title = p.title_row(_title(first_played=None, last_played=None))
    current = {**m.empty_progress(now="old"), "last_played_at": "2026-01-02"}
    row, changed = p.sync_row(current, title, None, now=NOW)
    assert row["last_played_at"] == "2026-01-02"
    assert row["started_at"] is None
    assert "last_played_at" not in changed
    assert "started_at" not in changed


def test_plan_rows_writes_the_linked_titles() -> None:
    state = _state()
    state["progress"] = {
        "alex": {
            ZELDA: {"ps4": {**m.empty_progress(now="old"), "play_status": "backlog"}}
        }
    }
    titles = [
        p.title_row(_title()),
        p.title_row(_title(title_id="CUSA02", name="Zelda", category="ps4_game")),
        p.title_row(_title(title_id="CUSA03", name="Hades")),
        p.title_row(_title(title_id="CUSA04", name="Deleted")),
        # A second title id of the same game and platform: the first one wins.
        p.title_row(_title(title_id="PPSA09", play_seconds=60)),
    ]
    links = {
        "PPSA01": {"game_id": CELESTE, "np_id": "NPWR1"},
        "CUSA02": {"game_id": ZELDA, "np_id": None},
        "CUSA04": {"game_id": None},
        "PPSA09": {"game_id": CELESTE},
    }
    plan = p.plan_rows(state, "alex", titles, {"NPWR1": TROPHY_SET}, links, now=NOW)
    assert [(r["game_id"], r["platform"]) for r in plan] == [
        (CELESTE, "ps5"),
        (ZELDA, "ps4"),
    ]
    celeste, zelda = plan
    assert celeste["previous"] is None
    assert celeste["row"]["trophies"] == TROPHY_SET
    assert celeste["row"]["playtime_minutes"] == 180
    assert celeste["changed"][0] == "play_status"
    assert zelda["previous"] == "backlog"
    assert zelda["row"]["play_status"] == "backlog"
    assert zelda["row"]["trophies"] is None
    assert "play_status" not in zelda["changed"]


def test_plan_rows_leaves_out_a_row_with_no_change() -> None:
    state = _state()
    title = p.title_row(_title())
    row, _ = p.sync_row(None, title, None, now="old")
    state["progress"] = {"alex": {CELESTE: {"ps5": row}}}
    links = {"PPSA01": {"game_id": CELESTE, "np_id": None}}
    assert p.plan_rows(state, "alex", [title], {}, links, now=NOW) == []
    # An unknown trophy set id gives no trophies.
    links = {"PPSA01": {"game_id": CELESTE, "np_id": "NPWR9"}}
    assert p.plan_rows(state, "alex", [title], {}, links, now=NOW) == []
    # Another person gets a new row.
    plan = p.plan_rows(state, "sam", [title], {}, links, now=NOW)
    assert [r["previous"] for r in plan] == [None]
