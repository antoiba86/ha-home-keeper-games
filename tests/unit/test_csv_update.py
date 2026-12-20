"""Unit tests for the updates of a CSV import."""

from __future__ import annotations

import csv
import io
from typing import Any

import ex.csv_io as cio
import ex.models as m
import pytest

OLD = "2026-10-05T12:00:00+00:00"
NOW = "2026-12-20T12:00:00+00:00"
CODE = "0045496420055"


def _library() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """A library with Hades (1 copy on a shelf) and Celeste (no copy)."""
    state = m.empty_state()
    state["rooms"]["r"] = {"id": "r", "name": "Office"}
    state["units"]["u"] = {"id": "u", "room_id": "r", "name": "Unit"}
    for key in ("a", "b"):
        state["shelves"][key] = {"id": key, "unit_id": "u", "name": f"Shelf {key}"}
    game = m.build_game(
        {
            "title": "Hades",
            "genres": ["Action", "Indie"],
            "tags": ["gift"],
            "release_date": "2020-09-03",
            "igdb_id": 113112,
        },
        now=OLD,
    )
    other = m.build_game({"title": "Celeste"}, now=OLD)
    state["games"] = {g["id"]: g for g in (game, other)}
    copy = m.build_copy(
        {
            "game_id": game["id"],
            "shelf_id": "a",
            "platform": "switch",
            "barcode": CODE,
            "acquired": "2026-03-05",
            "price": 20,
            "note": "signed",
        },
        now=OLD,
    )
    state["copies"][copy["id"]] = copy
    return state, game, copy


def _edit(text: str, game: str, /, **cells: str) -> str:
    """*text* with new cells in each row of the game *title*."""
    reader = csv.DictReader(io.StringIO(text, newline=""))
    rows = list(reader)
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=reader.fieldnames or [])
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, **cells} if row["title"] == game else row)
    return out.getvalue()


def _run(state: dict[str, Any], text: str, *, update: bool = True, **options: Any):
    return cio.apply_import(
        state,
        cio.parse(text),
        person_id="p",
        shelf_id=None,
        import_review=True,
        replace_progress=options.get("replace", False),
        now=NOW,
        updates=cio.read_cells(text) if update else None,
    )


def _changes(results: list[dict[str, Any]], title: str = "Hades") -> dict[str, Any]:
    row = next(r for r in results if r["title"] == title)
    return {c["field"]: (c["old"], c["new"]) for c in row["changes"]}


def test_an_export_with_no_edit_changes_nothing() -> None:
    state, _, _ = _library()
    new, counts, results = _run(state, cio.export(state, "p"))
    assert new == state
    assert counts["games_updated"] == counts["copies_updated"] == counts["errors"] == 0
    assert [r["changes"] for r in results] == [[], []]


def test_an_update_changes_the_game_and_its_copy() -> None:
    state, game, copy = _library()
    text = _edit(
        cio.export(state, "p"),
        "Hades",
        summary="Escape.",
        genres="Action; Roguelike",
        tags="gift; best",
        igdb_id="7",
        price="15",
        steelbook="true",
        condition="good",
        barcode="5026555",
        location="office / unit / shelf B",
        copy_note="in a box",
    )
    new, counts, results = _run(state, text)
    updated = new["games"][game["id"]]
    assert updated["summary"] == "Escape." and updated["igdb_id"] == 7
    assert updated["genres"] == ["Action", "Roguelike"]
    assert updated["tags"] == ["gift", "best"]
    assert updated["updated_at"] == NOW and updated["created_at"] == OLD
    stored = new["copies"][copy["id"]]
    assert (stored["price"], stored["steelbook"]) == (15, True)
    assert (stored["condition"], stored["barcode"]) == ("good", "5026555")
    assert (stored["shelf_id"], stored["note"]) == ("b", "in a box")
    assert (counts["games_updated"], counts["copies_updated"]) == (1, 1)
    assert counts["existing"] == 2 and counts["copies"] == 0
    assert cio.summary_of(counts, 0)["games_updated"] == 1
    assert cio.summary_of(counts, 0)["copies_updated"] == 1
    changes = _changes(results)
    assert changes["price"] == ("20", "15")
    assert changes["genres"] == ("Action; Indie", "Action; Roguelike")
    assert changes["location"] == (
        "Office / Unit / Shelf a",
        "Office / Unit / Shelf b",
    )
    assert changes["copy_note"] == ("signed", "in a box")
    assert changes["steelbook"] == ("false", "true")
    assert _changes(results, "Celeste") == {}
    # The argument does not change.
    assert state["games"][game["id"]]["summary"] == ""
    assert state["copies"][copy["id"]]["price"] == 20


def test_without_updates_an_edited_row_changes_nothing() -> None:
    state, _, _ = _library()
    text = _edit(cio.export(state, "p"), "Hades", price="15", summary="Escape.")
    new, counts, results = _run(state, text, update=False)
    assert new == state and _changes(results) == {}
    assert counts["games_updated"] == counts["copies_updated"] == 0


def test_an_empty_cell_or_a_missing_column_changes_nothing() -> None:
    state, game, copy = _library()
    blank = dict.fromkeys(cio.LIBRARY_COLUMNS, "")
    for name in ("game_id", "copy_id", "title"):
        del blank[name]
    text = _edit(cio.export(state, "p"), "Hades", **blank)
    assert _run(state, text)[0] == state
    short = f"game_id,copy_id,title,price\n{game['id']},{copy['id']},Hades,9\n"
    new, counts, _ = _run(state, short)
    assert counts["copies_updated"] == 1 and counts["games_updated"] == 0
    assert new["copies"][copy["id"]] == {**copy, "price": 9}


def test_only_an_id_updates_a_game() -> None:
    state, _, _ = _library()
    for text in (
        "title,summary\nHades,New\n",
        f"title,barcode,summary\nHades,{CODE},New\n",
        f"game_id,title,summary\n{'0' * 32},Hades,New\n",
    ):
        new, counts, _ = _run(state, text)
        assert new["games"] == state["games"] and counts["games_updated"] == 0


def test_a_new_row_still_adds_its_game() -> None:
    state, _, _ = _library()
    new, counts, _ = _run(state, "title,format\nTunic,physical\n")
    assert counts["new"] == counts["copies"] == 1
    assert len(new["games"]) == 3


def test_1_edited_row_of_a_game_with_2_copies_is_enough() -> None:
    state, game, _ = _library()
    second = m.build_copy({"game_id": game["id"], "platform": "pc"}, now=NOW)
    state["copies"][second["id"]] = second
    lines = cio.export(state, "p").split("\r\n")
    at = [i for i, line in enumerate(lines) if "Hades" in line]
    assert len(at) == 2
    for edited in at:
        one = list(lines)
        one[edited] = one[edited].replace("Hades", "Hades II")
        new, counts, _ = _run(state, "\r\n".join(one))
        assert new["games"][game["id"]]["title"] == "Hades II"
        assert counts["games_updated"] == 1 and counts["errors"] == 0
    # The same edit in each row is 1 change. 2 different edits are an error.
    both = "\r\n".join(lines).replace("Hades", "Hades II")
    assert _run(state, both)[1]["errors"] == 0
    lines[at[0]] = lines[at[0]].replace("Hades", "Hades II")
    lines[at[1]] = lines[at[1]].replace("Hades", "Hades 3")
    new, counts, results = _run(state, "\r\n".join(lines))
    assert new["games"][game["id"]]["title"] == "Hades II"
    bad = next(r for r in results if r["action"] == "error")
    assert bad["error"] == "csv_cell_unusable" and counts["errors"] == 1
    assert bad["placeholders"] == {"column": "title", "value": "Hades 3"}


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("price", "cheap"),
        ("value", "-3"),
        ("price", "1.234,50"),
        ("igdb_id", "x1"),
        ("steelbook", "maybe"),
        ("acquired", "soon"),
        ("acquired", "04/06/2026"),
        ("acquired", "31/31/2026"),
        ("release_date", "04/06/2021"),
        ("barcode", "4,54964E+10"),
        ("barcode", "5E+12"),
        ("title", "Had\ufffds"),
        ("location", "Office / Unit / Shelf z"),
        ("copy_id", "x"),
    ],
)
def test_a_cell_that_the_import_cannot_use(column: str, value: str) -> None:
    state, game, _ = _library()
    if column == "copy_id":
        # The copy of another game.
        other = next(g for g in state["games"].values() if g["id"] != game["id"])
        copy = m.build_copy({"game_id": other["id"]}, now=NOW)
        state["copies"][copy["id"]] = copy
        text = (
            f"game_id,copy_id,title,summary\n{game['id']},{copy['id']},Hades,New text\n"
        )
        value = copy["id"]
    else:
        text = _edit(
            cio.export(state, "p"), "Hades", **{"summary": "New text", column: value}
        )
    new, counts, results = _run(state, text)
    row = next(r for r in results if r["line"] == (1 if column == "copy_id" else 2))
    assert row["action"] == "error" and row["error"] == "csv_cell_unusable"
    assert row["placeholders"] == {"column": column, "value": value}
    assert counts["errors"] == 1 and counts["games_updated"] == 0
    # The good cells of the row change nothing either.
    assert new == state


def test_a_long_value_is_short_in_the_error_and_in_the_changes() -> None:
    state, _, _ = _library()
    text = _edit(cio.export(state, "p"), "Hades", price="x" * 500)
    assert len(_run(state, text)[2][1]["placeholders"]["value"]) == 100
    text = _edit(cio.export(state, "p"), "Hades", summary="y" * 500)
    assert _changes(_run(state, text)[2])["summary"] == ("", "y" * 100)


def test_what_a_spreadsheet_app_does_to_a_file_is_no_change() -> None:
    state, _, _ = _library()
    for acquired, release in (
        ("05/03/2026", "03/09/2020"),
        ("3/5/2026", "9/3/2020"),
        ("5.3.2026", "03-09-2020"),
        ("2026/03/05", "2020-09-03"),
    ):
        text = _edit(
            cio.export(state, "p"),
            "Hades",
            barcode=CODE.lstrip("0"),
            acquired=acquired,
            release_date=release,
            steelbook="FALSE",
            price="20,00",
            genres="Action;Indie",
        )
        new, counts, _ = _run(state, text)
        assert new == state and counts["errors"] == 0


def test_a_file_with_semicolons_and_decimal_commas() -> None:
    state, game, copy = _library()
    text = (
        '"game_id";"copy_id";"title";"price";"acquired";"tags"\r\n'
        f'{game["id"]};{copy["id"]};Hades;12,5;25/12/2026;"gift; best"\r\n'
    )
    new, counts, _ = _run(state, "\ufeff" + text)
    assert counts["errors"] == 0
    assert new["copies"][copy["id"]]["price"] == 12.5
    assert new["copies"][copy["id"]]["acquired"] == "2026-12-25"
    assert new["games"][game["id"]]["tags"] == ["gift", "best"]
    american = text.replace("25/12/2026", "12/25/2026")
    assert _run(state, american)[0]["copies"][copy["id"]]["acquired"] == "2026-12-25"
    # A comma file with a semicolon in the heading stays a comma file.
    assert cio.parse("title,a;b\nHades;x,1\n")[0]["title"] == "Hades;x"


def test_a_barcode_of_another_game_is_an_error() -> None:
    state, game, _ = _library()
    other = next(g for g in state["games"].values() if g["id"] != game["id"])
    taken = m.build_copy({"game_id": other["id"], "barcode": "111222"}, now=NOW)
    state["copies"][taken["id"]] = taken
    text = _edit(cio.export(state, "p"), "Hades", barcode="111222", format="")
    new, _, results = _run(state, text)
    row = next(r for r in results if r["title"] == "Hades")
    assert row["error"] == "duplicate_barcode" and new == state


def test_a_new_barcode_is_known_to_the_next_rows() -> None:
    state, game, copy = _library()
    text = (
        "game_id,copy_id,title,barcode\n"
        f"{game['id']},{copy['id']},Hades,777\n"
        ",,Other name,777\n"
    )
    _, counts, results = _run(state, text)
    assert results[1]["game_id"] == game["id"] and counts["new"] == 0


def test_a_digital_copy_has_no_shelf() -> None:
    state, _, copy = _library()
    text = _edit(cio.export(state, "p"), "Hades", format="digital")
    new, _, results = _run(state, text)
    assert new["copies"][copy["id"]]["shelf_id"] is None
    assert _changes(results)["location"] == ("Office / Unit / Shelf a", "")
    text = _edit(text, "Hades", location="Office / Unit / Shelf b")
    new, _, results = _run(state, text)
    assert results[1]["error"] == "digital_copy_no_shelf" and new == state


def test_progress_stays_on_the_old_platform_of_a_copy() -> None:
    state, game, copy = _library()
    done = m.empty_progress(now=OLD) | {"play_status": "completed"}
    state["progress"]["p"] = {game["id"]: {"switch": done}}
    text = _edit(cio.export(state, "p"), "Hades", platform="switch2")
    new, counts, _ = _run(state, text)
    assert new["copies"][copy["id"]]["platform"] == "switch2"
    assert new["progress"] == state["progress"] and counts["progress_kept"] == 1


def test_the_dates_of_the_progress() -> None:
    state, game, _ = _library()
    done = m.empty_progress(now=OLD) | {
        "play_status": "completed",
        "started_at": "2026-02-01",
        "completed_at": "2026-03-05",
    }
    state["progress"]["p"] = {game["id"]: {"switch": done}}
    text = _edit(
        cio.export(state, "p"),
        "Hades",
        started_at="01/02/2026",
        completed_at="25/03/2026",
    )
    new, _, _ = _run(state, text, replace=True)
    row = new["progress"]["p"][game["id"]]["switch"]
    assert (row["started_at"], row["completed_at"]) == ("2026-02-01", "2026-03-25")
    bad = _edit(text, "Hades", completed_at="04/06/2026", summary="New")
    new, counts, results = _run(state, bad, replace=True)
    assert new == state and counts["errors"] == 1
    assert results[1]["placeholders"]["column"] == "completed_at"
    # A progress row that stays does not need its dates.
    assert _run(state, bad)[1]["errors"] == 0
    # A new progress row needs them.
    state["progress"] = {}
    assert _run(state, bad)[1]["errors"] == 1


@pytest.mark.parametrize(
    ("value", "stored"),
    [("yes", True), ("1", True), ("TRUE", True), ("no", False), ("0", False)],
)
def test_the_words_of_the_steelbook_cell(value: str, stored: bool) -> None:
    state, _, copy = _library()
    state["copies"][copy["id"]]["steelbook"] = not stored
    text = _edit(cio.export(state, "p"), "Hades", steelbook=value)
    new, counts, _ = _run(state, text)
    assert counts["errors"] == 0
    assert new["copies"][copy["id"]]["steelbook"] is stored


def test_the_counts_and_the_columns_of_2_updated_games() -> None:
    state, game, _ = _library()
    other = next(g for g in state["games"].values() if g["id"] != game["id"])
    second = m.build_copy({"game_id": other["id"], "format": "digital"}, now=OLD)
    state["copies"][second["id"]] = second
    text = cio.export(state, "p")
    for title, code in (("Hades", "5026555"), ("Celeste", "5026556")):
        text = _edit(text, title, barcode=code, release_date="2021", franchise="F")
    new, counts, results = _run(state, text)
    assert (counts["games_updated"], counts["copies_updated"]) == (2, 2)
    assert new["games"][game["id"]]["release_date"] == "2021"
    assert _changes(results) == {
        "release_date": ("2020-09-03", "2021"),
        "franchise": ("", "F"),
        "barcode": (CODE, "5026555"),
    }
    # A copy that is digital now cannot go on a shelf.
    text = _edit(cio.export(state, "p"), "Celeste", location="Office / Unit / Shelf b")
    new, _, results = _run(state, text)
    row = next(r for r in results if r["title"] == "Celeste")
    assert row["error"] == "digital_copy_no_shelf" and new == state


def test_an_import_without_updates_adds_the_tags() -> None:
    state, game, _ = _library()
    text = _edit(cio.export(state, "p"), "Hades", tags="gift; best")
    new, counts, _ = _run(state, text, update=False)
    assert new["games"][game["id"]]["tags"] == ["gift", "best"]
    assert counts["tags"] == 1


def test_a_semicolon_file_with_line_breaks_in_a_cell() -> None:
    state, game, _ = _library()
    text = f'game_id;"title";summary\n{game["id"]};Hades;"One\nTwo"\n'
    new, _, _ = _run(state, text)
    assert new["games"][game["id"]]["summary"] == "One\nTwo"
    assert cio.parse('title;franchise\nHades;"a, b"\n')[0]["franchise"] == "a, b"


def test_the_error_of_a_barcode_names_it() -> None:
    state, game, _ = _library()
    other = next(g for g in state["games"].values() if g["id"] != game["id"])
    taken = m.build_copy({"game_id": other["id"], "barcode": "111222"}, now=NOW)
    state["copies"][taken["id"]] = taken
    text = _edit(cio.export(state, "p"), "Hades", barcode="111222")
    row = next(r for r in _run(state, text)[2] if r["title"] == "Hades")
    assert row["placeholders"] == {"barcode": "111222"}
