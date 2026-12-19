"""Component tests: websocket commands, entities, to-do lists, wishlist sync."""

from __future__ import annotations

import pytest
from homeassistant.components.todo import DOMAIN as TODO

ALICE = "p_alice"
BOB = "p_bob"
CAROL = "p_carol"
WS = "home_keeper_games/"


async def _send(client, **msg):
    await client.send_json_auto_id(msg)
    return await client.receive_json()


async def _game(call, **data):
    return (await call("add_game", {"title": "Dune", **data}))["game"]


async def test_get_state_shape_and_projection(hass, setup_entry, call, ws) -> None:
    game = await _game(call)
    copy = (await call("add_copy", {"game_id": game["id"], "price": 9}))["copy"]
    await call("lend_game", {"copy_id": copy["id"], "party": "Zed", "note": "n"})
    await call(
        "set_progress",
        {"game_id": game["id"], "person_id": CAROL, "review": "secret"},
    )
    admin = await ws("admin")
    reply = await _send(admin, type=WS + "get_state")
    assert reply["success"]
    result = reply["result"]
    assert set(result) == {
        "revision",
        "rooms",
        "units",
        "shelves",
        "games",
        "copies",
        "loans",
        "people",
        "me",
        "currency",
        "igdb",
        "home_keeper",
    }
    assert result["me"] == {"person_id": ALICE, "name": "Alice", "is_admin": True}
    assert result["currency"] == "EUR" and result["home_keeper"] == {"tab": True}
    assert result["igdb"] is False
    assert result["copies"][0]["price"] == 9 and result["loans"][0]["party"] == "Zed"
    assert result["loans"][0]["note"] == "n"
    assert result["games"][0]["owned"] is True
    assert result["games"][0]["progress"][CAROL]["other"]["review"] == "secret"
    user = await ws("user")
    reply = await _send(user, type=WS + "get_state")
    result = reply["result"]
    assert result["me"]["person_id"] == BOB and result["me"]["is_admin"] is False
    assert "price" not in result["copies"][0]
    assert not {"party", "note"} & set(result["loans"][0])
    assert "review" not in result["games"][0]["progress"][CAROL]["other"]


async def test_subscribe_pushes_changes(hass, setup_entry, call, ws) -> None:
    client = await ws("user")
    reply = await _send(client, type=WS + "subscribe")
    assert reply["success"]
    revision = reply["result"]["revision"]
    await call("add_room", {"name": "Den"})
    event = await client.receive_json()
    assert event["type"] == "event"
    assert event["event"] == {"type": "changed", "revision": revision + 1}


async def test_subscription_continues_after_a_reload(
    hass, setup_entry, call, ws
) -> None:
    client = await ws("user")
    assert (await _send(client, type=WS + "subscribe"))["success"]
    assert await hass.config_entries.async_reload(setup_entry.entry_id)
    await hass.async_block_till_done()
    revision = setup_entry.runtime_data.store.revision
    await call("add_room", {"name": "Den"})
    event = await client.receive_json()
    assert event["event"] == {"type": "changed", "revision": revision + 1}


async def test_twin_commands_share_the_gate(hass, setup_entry, ws) -> None:
    admin = await ws("admin")
    reply = await _send(admin, type=WS + "add_room", name="Den")
    assert reply["success"] and reply["result"]["room"]["name"] == "Den"
    reply = await _send(admin, type=WS + "delete_room", room_id="nope")
    assert not reply["success"]
    assert reply["error"]["code"] == "room_not_found"
    assert reply["error"]["message"] == "No room has the ID nope."
    user = await ws("user")
    reply = await _send(user, type=WS + "add_room", name="Den")
    assert reply["error"]["code"] == "unauthorized"
    game = await _send(admin, type=WS + "add_game", title="Dune")
    game_id = game["result"]["game"]["id"]
    key = {"type": WS + "set_progress", "game_id": game_id, "platform": "pc"}
    reply = await _send(user, **key, play_status="completed")
    assert reply["success"] and reply["result"]["person_id"] == BOB
    reply = await _send(user, **key, person_id=ALICE)
    assert reply["error"]["code"] == "unauthorized"
    reply = await _send(user, type=WS + "list_todo_entities")
    assert reply["error"]["code"] == "unauthorized"
    reply = await _send(admin, type=WS + "add_room")
    assert reply["error"]["code"] == "invalid_format"


async def test_list_todo_entities_skips_library_lists(
    hass, setup_entry, ws, todo_list
) -> None:
    admin = await ws("admin")
    reply = await _send(admin, type=WS + "list_todo_entities")
    assert reply["result"]["entities"] == [{"entity_id": todo_list, "name": "Books"}]


async def test_sensors(hass, setup_entry, call) -> None:
    game = await _game(call)
    await call("add_copy", {"game_id": game["id"]})
    await call("set_person_settings", {"person_id": ALICE, "yearly_goal": 12})
    await call(
        "set_progress",
        {"game_id": game["id"], "person_id": ALICE, "play_status": "completed"},
    )
    other = await _game(call, title="Emma")
    for platform in ("pc", "ps5"):
        await call(
            "set_progress",
            {
                "game_id": other["id"],
                "person_id": BOB,
                "platform": platform,
                "play_status": "playing",
            },
        )
    assert hass.states.get("sensor.home_keeper_games_games").state == "1"
    done = hass.states.get("sensor.home_keeper_games_alice_games_completed_this_year")
    assert done.state == "1"
    assert done.attributes["goal"] == 12 and "pages" not in done.attributes
    assert done.attributes["person_id"] == ALICE
    now = hass.states.get("sensor.home_keeper_games_bob_playing_now")
    assert now.state == "1" and now.attributes["games"] == ["Emma"]


async def test_backlog_list(hass, setup_entry, call) -> None:
    entity = "todo.home_keeper_games_bob_backlog"
    game = await _game(call)
    await call(
        "set_progress",
        {
            "game_id": game["id"],
            "person_id": BOB,
            "platform": "pc",
            "play_status": "backlog",
        },
    )
    items = await hass.services.async_call(
        TODO,
        "get_items",
        {},
        target={"entity_id": entity},
        blocking=True,
        return_response=True,
    )
    assert items[entity]["items"] == [
        {
            "uid": f"{game['id']}:pc",
            "summary": "Dune",
            "status": "needs_action",
        }
    ]
    assert hass.states.get(entity).state == "1"
    await hass.services.async_call(
        TODO,
        "update_item",
        {"item": f"{game['id']}:pc", "status": "completed"},
        target={"entity_id": entity},
        blocking=True,
    )
    store = setup_entry.runtime_data.store
    assert store.progress_row(BOB, game["id"], "pc")["play_status"] == "completed"
    # A game with no copy goes on the other platform.
    await hass.services.async_call(
        TODO, "add_item", {"item": "dune"}, target={"entity_id": entity}, blocking=True
    )
    assert store.progress_row(BOB, game["id"], "other")["play_status"] == "backlog"
    # A game with copies on 1 platform goes on that platform.
    await call("add_copy", {"game_id": game["id"], "platform": "switch"})
    await hass.services.async_call(
        TODO, "add_item", {"item": "Dune"}, target={"entity_id": entity}, blocking=True
    )
    assert store.progress_row(BOB, game["id"], "switch")["play_status"] == "backlog"
    await hass.services.async_call(
        TODO,
        "add_item",
        {"item": "A new game"},
        target={"entity_id": entity},
        blocking=True,
    )
    new = next(b for b in store.state["games"].values() if b["title"] == "A new game")
    assert new["needs_details"] is True
    assert store.progress_row(BOB, new["id"], "other")["play_status"] == "backlog"
    await hass.services.async_call(
        TODO,
        "remove_item",
        {"item": [f"{new['id']}:other"]},
        target={"entity_id": entity},
        blocking=True,
    )
    assert store.progress_row(BOB, new["id"], "other") is None
    assert store.progress_row(BOB, game["id"], "pc")["play_status"] == "completed"


async def test_wishlist_sync(hass, setup_entry, call, todo_list) -> None:
    await call("set_person_settings", {"person_id": BOB, "wishlist_todo": todo_list})
    game = await _game(call, title="Emma")
    await call(
        "add_to_wishlist", {"game_id": game["id"], "person_id": BOB, "buy": True}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    state = hass.states.get(todo_list)
    assert state.state == "1"
    entry = setup_entry.runtime_data.store.state["games"][game["id"]]["wishlist"]
    assert entry["todo_entity"] == todo_list and entry["todo_uid"]
    # Completed on the list: the game is bought and the item stays.
    await hass.services.async_call(
        TODO,
        "update_item",
        {"item": "Emma", "status": "completed"},
        target={"entity_id": todo_list},
        blocking=True,
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    entry = setup_entry.runtime_data.store.state["games"][game["id"]]["wishlist"]
    assert entry["bought"] is True and entry["todo_uid"] is None
    items = await hass.services.async_call(
        TODO,
        "get_items",
        {},
        target={"entity_id": todo_list},
        blocking=True,
        return_response=True,
    )
    assert [i["status"] for i in items[todo_list]["items"]] == ["completed"]
    # A second game that leaves the wishlist loses its item.
    other = await _game(call, title="Persuasion")
    await call(
        "add_to_wishlist", {"game_id": other["id"], "person_id": BOB, "buy": True}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(todo_list).state == "1"
    await call("remove_from_wishlist", {"game_id": other["id"]})
    await hass.async_block_till_done(wait_background_tasks=True)
    items = await hass.services.async_call(
        TODO,
        "get_items",
        {},
        target={"entity_id": todo_list},
        blocking=True,
        return_response=True,
    )
    assert [i["summary"] for i in items[todo_list]["items"]] == ["Emma"]
    assert setup_entry.runtime_data.store.state["todo_orphans"] == []


async def _todo_items(hass, entity: str) -> list[dict]:
    items = await hass.services.async_call(
        TODO,
        "get_items",
        {},
        target={"entity_id": entity},
        blocking=True,
        return_response=True,
    )
    return items[entity]["items"]


async def test_first_copy_of_a_wishlist_game_clears_the_wishlist(
    hass, setup_entry, call, todo_list
) -> None:
    from pytest_homeassistant_custom_component.common import async_capture_events

    removed = async_capture_events(hass, "home_keeper_games_wishlist_removed")
    added = async_capture_events(hass, "home_keeper_games_copy_added")
    await call("set_person_settings", {"person_id": BOB, "wishlist_todo": todo_list})
    game = await _game(call, title="Emma")
    await call(
        "add_to_wishlist", {"game_id": game["id"], "person_id": BOB, "buy": True}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(await _todo_items(hass, todo_list)) == 1
    # The first copy, with the barcode of its case, comes from the wishlist.
    reply = await call("add_copy", {"game_id": game["id"], "barcode": "9780441478125"})
    assert reply["from_wishlist"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    store = setup_entry.runtime_data.store
    assert store.state["games"][game["id"]]["wishlist"] is None
    assert await _todo_items(hass, todo_list) == []
    assert [e.data["person_id"] for e in removed] == [BOB]
    assert removed[0].data["game_id"] == game["id"]
    assert [e.data["copy_id"] for e in added] == [reply["copy"]["id"]]
    # A second copy is not from the wishlist.
    again = await call(
        "scan_barcode", {"barcode": "9780441478125", "on_duplicate": "add_copy"}
    )
    assert again["result"] == "added" and again["from_wishlist"] is False
    skipped = await call(
        "scan_barcode", {"barcode": "9780441478125", "on_duplicate": "skip"}
    )
    assert skipped["from_wishlist"] is False
    # add_copy clears the wishlist too.
    other = await _game(call, title="Persuasion")
    await call("add_to_wishlist", {"game_id": other["id"], "person_id": BOB})
    reply = await call("add_copy", {"game_id": other["id"]})
    assert reply["from_wishlist"] is True
    assert store.state["games"][other["id"]]["wishlist"] is None
    assert len(removed) == 2


def _todo_entity(hass, entity_id: str):
    from homeassistant.components.todo import DATA_COMPONENT

    return hass.data[DATA_COMPONENT].get_entity(entity_id)


async def test_backlog_list_refuses_other_users(
    hass, setup_entry, call, persons
) -> None:
    from homeassistant.components.todo import TodoItem, TodoItemStatus
    from homeassistant.core import Context
    from homeassistant.exceptions import HomeAssistantError

    store = setup_entry.runtime_data.store
    game = await _game(call)
    bob_id = persons["user"].id
    own = _todo_entity(hass, "todo.home_keeper_games_bob_backlog")
    other = _todo_entity(hass, "todo.home_keeper_games_alice_backlog")
    uid = f"{game['id']}:other"
    # Bob changes his own list.
    own.async_set_context(Context(user_id=bob_id))
    await own.async_create_todo_item(TodoItem(summary="Dune"))
    assert store.progress_row(BOB, game["id"], "other")["play_status"] == "backlog"
    # Bob cannot change the list of Alice.
    await call(
        "set_progress",
        {
            "game_id": game["id"],
            "person_id": ALICE,
            "platform": "other",
            "play_status": "backlog",
        },
    )
    other.async_set_context(Context(user_id=bob_id))
    for attempt in (
        other.async_create_todo_item(TodoItem(summary="Dune")),
        other.async_update_todo_item(
            TodoItem(uid=uid, status=TodoItemStatus.COMPLETED)
        ),
        other.async_delete_todo_items([uid]),
    ):
        with pytest.raises(HomeAssistantError) as info:
            await attempt
        assert info.value.translation_key == "todo_not_allowed"
        assert info.value.translation_placeholders == {"person": "Alice"}
    assert store.progress_row(ALICE, game["id"], "other")["play_status"] == "backlog"
    # The admin user changes any list.
    own.async_set_context(Context(user_id=persons["admin"].id))
    await own.async_update_todo_item(TodoItem(uid=uid, status=TodoItemStatus.COMPLETED))
    row = store.progress_row(BOB, game["id"], "other")
    assert row["play_status"] == "completed"
    # Through the todo service, a user with no person cannot change the list.
    dan = await hass.auth.async_create_user("Dan", group_ids=["system-users"])
    with pytest.raises(HomeAssistantError) as info:
        await hass.services.async_call(
            TODO,
            "remove_item",
            {"item": [uid]},
            target={"entity_id": "todo.home_keeper_games_alice_backlog"},
            blocking=True,
            context=Context(user_id=dan.id),
        )
    assert info.value.translation_key == "todo_not_allowed"
    assert store.progress_row(ALICE, game["id"], "other")["play_status"] == "backlog"


async def test_entities_are_unavailable_while_sharing_is_off(
    hass, setup_entry, call, ws
) -> None:
    game = await _game(call)
    await call(
        "set_progress",
        {
            "game_id": game["id"],
            "person_id": BOB,
            "platform": "pc",
            "play_status": "backlog",
        },
    )
    ids = (
        "todo.home_keeper_games_bob_backlog",
        "sensor.home_keeper_games_bob_games_completed_this_year",
        "sensor.home_keeper_games_bob_playing_now",
    )
    assert all(hass.states.get(e).state != "unavailable" for e in ids)
    await call("set_person_settings", {"person_id": BOB, "share_progress": False})
    await hass.async_block_till_done()
    for entity_id in ids:
        state = hass.states.get(entity_id)
        assert state.state == "unavailable", entity_id
        assert "games" not in state.attributes and "goal" not in state.attributes
    # The to-do list gives no items while sharing is off.
    assert _todo_entity(hass, ids[0]).todo_items == []
    client = await ws("admin")
    reply = await _send(client, type="todo/item/list", entity_id=ids[0])
    assert reply["result"] == {"items": []}
    # Alice still shares her progress.
    alice = hass.states.get("sensor.home_keeper_games_alice_playing_now")
    assert alice.state == "0"
    await call("set_person_settings", {"person_id": BOB, "share_progress": True})
    await hass.async_block_till_done()
    assert hass.states.get(ids[0]).state == "1"
    assert hass.states.get(ids[2]).state == "0"
