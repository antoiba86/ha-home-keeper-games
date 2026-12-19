"""Unit tests for the read projections: a reply never leaks."""

from __future__ import annotations

import json
import time

import ex.models as m
import ex.projections as pr
import pytest

NOW = "2026-10-05T12:00:00+00:00"
PERSONS = [
    {"person_id": "alice", "name": "Alice", "entity_id": "person.alice"},
    {"person_id": "bob", "name": "Bob", "entity_id": "person.bob"},
    {"person_id": "carol", "name": "Carol", "entity_id": "person.carol"},
]


def _state() -> dict:
    state = m.empty_state()
    state["rooms"]["r"] = {"id": "r", "name": "Den", "area_id": None, "order": 1}
    state["rooms"]["q"] = {"id": "q", "name": "Attic", "area_id": None, "order": 0}
    state["units"]["k"] = {
        "id": "k",
        "room_id": "r",
        "name": "Left",
        "note": "",
        "order": 0,
    }
    state["shelves"]["s"] = {"id": "s", "unit_id": "k", "name": "Top", "order": 0}
    dune = m.build_game(
        {
            "title": "Dune",
            "genres": ["Strategy"],
            "tags": ["sf"],
            "franchise": "Herbert",
        },
        now=NOW,
    )
    dune["id"] = "dune"
    emma = m.build_game({"title": "Emma", "franchise": "Austen"}, now=NOW)
    emma["id"] = "emma"
    emma["cover"] = {"kind": "custom", "file": "emma-0a1b2c3d.jpg"}
    state["games"] = {"dune": dune, "emma": emma}
    copy = m.build_copy(
        {
            "game_id": "dune",
            "shelf_id": "s",
            "price": 10,
            "value": 20,
            "acquired_from": "Shop",
        },
        now=NOW,
    )
    copy["id"] = "c1"
    copy["barcode"] = "9780441013593"
    state["copies"]["c1"] = copy
    loan = m.build_loan(
        {
            "direction": "out",
            "copy_id": "c1",
            "game_id": "dune",
            "party": "Zed",
            "note": "Call +34 600",
        },
        today="2026-10-01",
    )
    loan["id"] = "l1"
    state["loans"]["l1"] = loan
    row = {**m.empty_progress(now=NOW), "play_status": "completed", "review": "secret"}
    state["progress"] = {
        "alice": {"dune": {"ps5": dict(row)}},
        "bob": {"dune": {"ps5": {**row, "play_status": "playing"}}},
        "carol": {"dune": {"ps5": {**row, "play_status": "backlog"}}},
    }
    state["people"] = {"carol": {"share_progress": False}}
    return state


def test_cover_url() -> None:
    assert pr.cover_url({"id": "b", "cover": {"kind": "none", "file": None}}) is None
    assert pr.cover_url({"id": "b"}) is None
    assert pr.cover_url({"id": "b", "cover": {"kind": "custom", "file": None}}) is None
    assert pr.cover_url({"id": "b", "cover": {"kind": "none", "file": "b-1.jpg"}}) is (
        None
    )
    assert (
        pr.cover_url({"id": "b", "cover": {"kind": "custom", "file": "b-ab12.jpg"}})
        == "/api/home_keeper_games/cover/b?v=ab12"
    )


def test_admin_reads_everything() -> None:
    state = _state()
    reply = pr.project_state(
        state,
        persons=PERSONS,
        viewer="alice",
        is_admin=True,
        viewer_name="Alice",
        currency="EUR",
        tab=True,
        revision=7,
        igdb=True,
    )
    assert reply["revision"] == 7 and reply["currency"] == "EUR"
    assert reply["igdb"] is True
    assert reply["me"] == {"person_id": "alice", "name": "Alice", "is_admin": True}
    assert reply["home_keeper"] == {"tab": True}
    assert [r["id"] for r in reply["rooms"]] == ["q", "r"]
    assert reply["copies"][0]["price"] == 10
    assert reply["loans"][0]["party"] == "Zed"
    dune = next(b for b in reply["games"] if b["id"] == "dune")
    assert set(dune["progress"]) == {"alice", "bob", "carol"}
    assert dune["progress"]["carol"]["ps5"]["review"] == "secret"
    assert dune["owned"] is True and dune["copy_count"] == 1
    emma = next(b for b in reply["games"] if b["id"] == "emma")
    assert emma["owned"] is False and emma["cover_url"].endswith("?v=0a1b2c3d")
    assert [b["id"] for b in reply["games"]] == ["dune", "emma"]
    assert list(reply["people"]) == ["alice", "bob", "carol"]
    carol = reply["people"]["carol"]
    assert carol["share_progress"] is False and "wishlist_todo" in carol
    assert "catalog_accounts" not in reply


def test_non_admin_projection_never_leaks() -> None:
    state = _state()
    reply = pr.project_state(
        state,
        persons=PERSONS,
        viewer="bob",
        is_admin=False,
        currency="EUR",
        tab=False,
        revision=1,
    )
    assert reply["igdb"] is False
    text = json.dumps(reply)
    for secret in ("Zed", "Shop", "+34 600", '"price"', '"value"', '"party"'):
        assert secret not in text, secret
    dune = next(b for b in reply["games"] if b["id"] == "dune")
    assert set(dune["progress"]) == {"alice", "bob"}
    assert dune["progress"]["bob"]["ps5"]["review"] == "secret"
    assert "review" not in dune["progress"]["alice"]["ps5"]
    assert dune["progress"]["alice"]["ps5"]["play_status"] == "completed"
    copy = reply["copies"][0]
    assert not {"price", "value", "acquired_from"} & set(copy)
    assert not {"party", "note"} & set(reply["loans"][0])
    alice = reply["people"]["alice"]
    bob = reply["people"]["bob"]
    assert "wishlist_todo" not in alice and "wishlist_todo" in bob
    assert reply["me"]["is_admin"] is False
    assert state["copies"]["c1"]["price"] == 10, "the projection must copy"


def test_wishlist_todo_ids_of_another_person_are_hidden() -> None:
    state = _state()
    entry = m.build_wishlist("alice", buy=True, now=NOW)
    entry |= {"todo_entity": "todo.alice", "todo_uid": "u1"}
    state["games"]["emma"]["wishlist"] = entry
    emma = state["games"]["emma"]
    for viewer, is_admin, hidden in (
        ("bob", False, True),
        (None, False, True),
        ("alice", False, False),
        ("bob", True, False),
    ):
        out = pr.project_game(state, emma, viewer=viewer, is_admin=is_admin)
        assert out["wishlist"]["person_id"] == "alice" and out["wishlist"]["buy"]
        assert ("todo_entity" in out["wishlist"]) is not hidden
        assert ("todo_uid" in out["wishlist"]) is not hidden
    assert emma["wishlist"]["todo_entity"] == "todo.alice", "the projection must copy"
    assert (
        pr.project_game(state, state["games"]["dune"], viewer="bob", is_admin=False)[
            "wishlist"
        ]
        is None
    )
    assert state["progress"]["alice"]["dune"]["ps5"]["review"] == "secret"


def test_viewer_with_no_person() -> None:
    state = _state()
    state["progress"]["alice"]["dune"]["pc"] = {**m.empty_progress(now=NOW)}
    state["progress"]["alice"]["emma"] = {}
    rows = pr.visible_progress(state, "dune", viewer=None, is_admin=False)
    assert set(rows) == {"alice", "bob"}
    assert set(rows["alice"]) == {"ps5", "pc"}
    assert all("review" not in row for by in rows.values() for row in by.values())
    assert pr.visible_progress(state, "emma", viewer=None, is_admin=True) == {}


def test_game_detail() -> None:
    state = _state()
    detail = pr.game_detail(state, "dune", viewer="bob", is_admin=False)
    assert detail["copies"][0]["location"] == ["Den", "Left", "Top"]
    assert "price" not in detail["copies"][0]
    assert not {"party", "note"} & set(detail["loans"][0])
    assert pr.game_detail(state, "nope", viewer=None, is_admin=True) is None
    admin = pr.game_detail(state, "dune", viewer=None, is_admin=True)
    assert admin["copies"][0]["price"] == 10 and admin["loans"][0]["party"] == "Zed"
    assert admin["loans"][0]["note"] == "Call +34 600"


@pytest.mark.parametrize(
    ("filters", "ids"),
    [
        ({}, ["dune", "emma"]),
        ({"query": "herbert"}, ["dune"]),
        ({"query": "SF"}, ["dune"]),
        ({"query": "9780441013593"}, ["dune"]),
        ({"query": "austen"}, ["emma"]),
        ({"query": "zzz"}, []),
        ({"owned": True}, ["dune"]),
        ({"owned": False}, ["emma"]),
        ({"shelf_id": "s"}, ["dune"]),
        ({"shelf_id": "x"}, []),
        ({"room_id": "r"}, ["dune"]),
        ({"room_id": "q"}, []),
        ({"play_status": "completed", "person_id": "alice"}, ["dune"]),
        ({"play_status": "backlog", "person_id": "alice"}, []),
        ({"play_status": "backlog", "person_id": "carol"}, ["dune"]),
        ({"limit": 1}, ["dune"]),
    ],
)
def test_list_games_filters(filters: dict, ids: list[str]) -> None:
    rows = pr.list_games(_state(), filters, viewer="alice", is_admin=True)
    assert [b["id"] for b in rows] == ids


def test_people_projection() -> None:
    rows = pr.project_people(_state(), PERSONS, viewer="alice", is_admin=True)
    assert rows[0] == {
        "person_id": "alice",
        "name": "Alice",
        "entity_id": "person.alice",
        "share_progress": True,
        "wishlist_todo": None,
        "yearly_goal": None,
    }


def test_stats() -> None:
    state = _state()
    done = {**m.empty_progress(now=NOW), "play_status": "completed"}
    alice = state["progress"]["alice"]
    alice["dune"]["ps5"]["completed_at"] = "2026-03-01"
    alice["dune"]["pc"] = {**done, "completed_at": "2026-04-01"}
    alice["emma"] = {"ps5": {**done, "completed_at": "2025-12-31"}}
    alice["gone"] = {"ps5": {**done, "completed_at": "2026-01-01"}}
    assert pr.games_completed_in_year(state, "alice", 2026) == 1
    assert pr.games_completed_in_year(state, "alice", 2025) == 1
    assert pr.games_completed_in_year(state, "nobody", 2026) == 0
    alice["emma"]["ps5"]["play_status"] = "abandoned"
    assert pr.games_completed_in_year(state, "alice", 2025) == 0
    playing = {**m.empty_progress(now="2026-10-06"), "play_status": "playing"}
    bob = state["progress"]["bob"]
    bob["emma"] = {"pc": playing, "ps4": {**playing, "updated_at": "2020"}}
    bob["dune"]["pc"] = {**playing, "updated_at": "2026-10-07"}
    bob["gone"] = {"ps5": playing}
    assert pr.playing_now(state, "bob") == ["Dune", "Emma"]
    assert pr.playing_now(state, "nobody") == []
    carol = state["progress"]["carol"]
    carol["emma"] = {"pc": m.empty_progress(now="2026-01-01")}
    carol["dune"]["pc"] = m.empty_progress(now="2027-01-01")
    carol["gone"] = {"pc": m.empty_progress(now="2020-01-01")}
    rows = [(g["id"], p) for g, p in pr.backlog(state, "carol")]
    assert rows == [("emma", "pc"), ("dune", "ps5"), ("dune", "pc")]
    assert pr.owned_game_count(state) == 1
    assert pr.loans_out_count(state) == 1
    state["loans"]["l1"]["due"] = "2026-10-04"
    assert pr.loans_overdue_count(state, "2026-10-05") == 1
    assert pr.loans_overdue_count(state, "2026-10-04") == 0
    state["loans"]["l1"]["returned"] = "2026-10-05"
    assert pr.loans_out_count(state) == 0


def test_project_state_is_fast_for_5000_games() -> None:
    state = m.empty_state()
    for index in range(5000):
        game = m.build_game({"title": f"Game {index}", "genres": ["A"]}, now=NOW)
        state["games"][game["id"]] = game
        copy = m.build_copy({"game_id": game["id"]}, now=NOW)
        state["copies"][copy["id"]] = copy
        rows = state["progress"].setdefault("alice", {})
        rows[game["id"]] = {"ps5": m.empty_progress(now=NOW)}
    start = time.perf_counter()
    reply = pr.project_state(
        state,
        persons=PERSONS,
        viewer="bob",
        is_admin=False,
        currency="EUR",
        tab=True,
        revision=1,
    )
    pr.list_games(state, {"query": "game 4999"}, viewer="bob", is_admin=False)
    assert len(reply["games"]) == 5000
    assert time.perf_counter() - start < 2.0


def _export_section() -> dict:
    return {
        "format": 1,
        "copies": [{"id": "c", "price": 3, "value": 4, "acquired_from": "Shop"}],
        "loans": [{"id": "l", "party": "Sam", "note": "n", "due": None}],
        "progress": [
            {
                "person_id": "a",
                "games": [{"game_id": "b", "platform": "pc", "review": "x"}],
            }
        ],
        "people": [
            {
                "person_id": "a",
                "share_progress": True,
                "wishlist_todo": "todo.x",
                "wishlist_todo_name": "X",
            }
        ],
    }


def test_project_export_admin_reads_everything() -> None:
    section = _export_section()
    out = pr.project_export(section, is_admin=True)
    assert out == section
    out["copies"][0]["price"] = 99
    assert section["copies"][0]["price"] == 3


def test_project_export_non_admin_never_leaks() -> None:
    section = _export_section()
    out = pr.project_export(section, is_admin=False)
    assert out["copies"] == [{"id": "c"}]
    assert out["loans"] == [{"id": "l", "due": None}]
    assert out["progress"] == [
        {"person_id": "a", "games": [{"game_id": "b", "platform": "pc"}]}
    ]
    assert out["people"] == [{"person_id": "a", "share_progress": True}]
    assert out["format"] == 1
    assert section == _export_section()
