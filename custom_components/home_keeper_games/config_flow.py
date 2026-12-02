"""The config flow and the options flow of Home Keeper Games.

The integration has 1 config entry. The flow first checks Home Keeper. If Home
Keeper is not installed, not set up or too old, the flow stops with the reason
and a link. The settings are the currency of the prices and values of the copies,
with the currency of Home Assistant as default, and the optional IGDB keys.
The options flow has the same fields, then a step for the consoles of the
activity listener (keep or remove the consoles, and add 1), then a step for the
PSN accounts of the PSN sync (keep or remove the accounts, and sign in 1 person).
It merges its input into the stored options, so a key that the form does not
show stays.

The IGDB keys are a Twitch client ID and client secret. The flow gets a token with
them before it saves them, in the entry data. The secret field never shows the
stored secret: an empty secret with the same client ID keeps it, and an empty
client ID removes both keys.

The PSN sign-in of a person is an NPSSO token. The flow signs in with it before
it saves it, in the entry data. The options keep only the online ID. A person who
signs in again gets the new token in place of the old one.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import people, psn_client
from .activity import CONSOLE_PLATFORMS, clean_consoles
from .barcode_client import BarcodeClient, TokenRefused, barcode_urls
from .const import (
    BARCODE_SOURCES,
    CONF_BARCODE_SOURCE,
    CONF_CONSOLES,
    CONF_CURRENCY,
    CONF_IGDB_CLIENT_ID,
    CONF_IGDB_CLIENT_SECRET,
    CONF_PSN_ACCOUNTS,
    CONF_PSN_NPSSO,
    CONF_SCANDEX_TOKEN,
    DEFAULT_BARCODE_SOURCE,
    DEFAULT_CURRENCY,
    DOMAIN,
    NAME,
)
from .home_keeper import async_check, placeholders
from .igdb import IgdbClient, igdb_urls
from .models import LibraryError
from .nintendo import NINTENDO_PLATFORMS, SENSOR_PREFIX, USAGE_DOMAIN
from .psn import clean_accounts

_IGDB_KEYS = (CONF_IGDB_CLIENT_ID, CONF_IGDB_CLIENT_SECRET)
# The page that shows the NPSSO token of the PSN account that is signed in.
PSN_SSO_URL = "https://ca.account.sony.com/api/v1/ssocookie"
_FLOW_ERRORS = {"invalid_igdb_auth": "invalid_igdb_auth"}


_SCANDEX_REMOVE = "scandex_remove"
_SOURCE_LABELS = {"scandex": "ScanDex", "upcitemdb": "UPCitemdb"}


def _schema(
    currency: str, client_id: str, source: str, *, has_token: bool = False
) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(CONF_CURRENCY, default=currency): str,
        vol.Optional(
            CONF_IGDB_CLIENT_ID, description={"suggested_value": client_id}
        ): str,
        vol.Optional(CONF_IGDB_CLIENT_SECRET): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
        vol.Optional(CONF_SCANDEX_TOKEN): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
    if has_token:
        fields[vol.Optional(_SCANDEX_REMOVE, default=False)] = BooleanSelector()
    fields[vol.Required(CONF_BARCODE_SOURCE, default=source)] = SelectSelector(
        SelectSelectorConfig(
            options=[
                SelectOptionDict(value=key, label=_SOURCE_LABELS[key])
                for key in BARCODE_SOURCES
            ]
        )
    )
    return vol.Schema(fields)


async def async_scandex_data(
    hass: HomeAssistant, user_input: dict[str, Any], stored: Mapping[str, Any]
) -> tuple[dict[str, str], str | None]:
    """The ScanDex token to store from the form, and an error key or None.

    ``{}`` stores no token. An empty field keeps the stored token, and the remove
    box drops it. A new token must work with ScanDex first, so a wrong token
    never gets into the entry.
    """
    if user_input.get(_SCANDEX_REMOVE):
        return {}, None
    token = str(user_input.get(CONF_SCANDEX_TOKEN) or "").strip()
    if not token:
        kept = stored.get(CONF_SCANDEX_TOKEN)
        return ({CONF_SCANDEX_TOKEN: kept} if kept else {}), None
    client = BarcodeClient(hass, lambda: None, lambda: None, **barcode_urls(os.environ))
    try:
        await client.async_check_token(token)
    except TokenRefused:
        return {}, "invalid_scandex_token"
    except (TimeoutError, aiohttp.ClientError, ValueError):
        return {}, "scandex_cannot_connect"
    return {CONF_SCANDEX_TOKEN: token}, None


def _source(user_input: Mapping[str, Any] | None, options: Mapping[str, Any]) -> str:
    value = (user_input or {}).get(CONF_BARCODE_SOURCE) or options.get(
        CONF_BARCODE_SOURCE
    )
    return value if value in BARCODE_SOURCES else DEFAULT_BARCODE_SOURCE


async def async_igdb_data(
    hass: HomeAssistant, user_input: dict[str, Any], stored: Mapping[str, Any]
) -> tuple[dict[str, str], str | None]:
    """The IGDB keys to store from the form, and an error key or None.

    ``{}`` stores no keys. Keys that are new get a token first, so a wrong key
    never gets into the entry.
    """
    client_id = str(user_input.get(CONF_IGDB_CLIENT_ID) or "").strip()
    secret = str(user_input.get(CONF_IGDB_CLIENT_SECRET) or "").strip()
    if not client_id:
        return {}, ("igdb_keys_incomplete" if secret else None)
    if not secret:
        if stored.get(CONF_IGDB_CLIENT_ID) == client_id and stored.get(
            CONF_IGDB_CLIENT_SECRET
        ):
            return {key: stored[key] for key in _IGDB_KEYS}, None
        return {}, "igdb_keys_incomplete"
    client = IgdbClient(hass, lambda: None, **igdb_urls(os.environ))
    try:
        await client.async_check_keys(client_id, secret)
    except LibraryError as err:
        return {}, _FLOW_ERRORS.get(err.key, "cannot_connect")
    return {CONF_IGDB_CLIENT_ID: client_id, CONF_IGDB_CLIENT_SECRET: secret}, None


def clean_currency(value: Any) -> str | None:
    """An upper-case code of 3 letters, or None."""
    text = str(value or "").strip().upper()
    return text if len(text) == 3 and text.isalpha() else None


def merge_flow_input(entry: ConfigEntry, user_input: dict[str, Any]) -> dict[str, Any]:
    """The stored options with the form input on top."""
    return {**entry.options, **user_input}


class LibraryConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add the 1 config entry of the library."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the currency."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if (reason := await async_check(self.hass)) is not None:
            return self.async_abort(
                reason=reason, description_placeholders=placeholders(reason)
            )
        default = self.hass.config.currency or DEFAULT_CURRENCY
        errors: dict[str, str] = {}
        client_id = ""
        if user_input is not None:
            client_id = str(user_input.get(CONF_IGDB_CLIENT_ID) or "")
            currency = clean_currency(user_input.get(CONF_CURRENCY))
            if currency is None:
                errors[CONF_CURRENCY] = "invalid_currency"
            else:
                keys, error = await async_igdb_data(self.hass, user_input, {})
                if error is None:
                    token, error = await async_scandex_data(self.hass, user_input, {})
                if error is None:
                    return self.async_create_entry(
                        title=NAME,
                        data={**keys, **token},
                        options={
                            CONF_CURRENCY: currency,
                            CONF_BARCODE_SOURCE: _source(user_input, {}),
                        },
                    )
                errors["base"] = error
            default = str(user_input.get(CONF_CURRENCY) or default)
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(default, client_id, _source(user_input, {})),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return LibraryOptionsFlow()


_PLATFORM_LABELS = {
    "ps5": "PS5",
    "ps4": "PS4",
    "ps3": "PS3",
    "pc": "PC",
    "switch2": "Switch 2",
    "switch": "Switch",
}


def _consoles_schema(
    consoles: list[dict[str, str]], persons: list[dict[str, Any]]
) -> vol.Schema:
    names = {p["person_id"]: str(p["name"]) for p in persons}
    fields: dict[Any, Any] = {}
    if consoles:
        keep = [
            SelectOptionDict(
                value=c["entity_id"],
                label=" · ".join(
                    (
                        c["entity_id"],
                        names.get(c["person_id"], c["person_id"]),
                        _PLATFORM_LABELS.get(c["platform"], c["platform"]),
                    )
                ),
            )
            for c in consoles
        ]
        fields[vol.Optional("keep", default=[c["entity_id"] for c in consoles])] = (
            SelectSelector(SelectSelectorConfig(options=keep, multiple=True))
        )
    fields[vol.Optional("entity_id")] = EntitySelector(
        EntitySelectorConfig(
            filter=[
                {"domain": "media_player"},
                {"domain": "sensor", "integration": USAGE_DOMAIN},
            ]
        )
    )
    fields[vol.Optional("person_id")] = SelectSelector(
        SelectSelectorConfig(
            options=[
                SelectOptionDict(value=p["person_id"], label=str(p["name"]))
                for p in persons
            ]
        )
    )
    fields[vol.Optional("platform", default="ps5")] = SelectSelector(
        SelectSelectorConfig(
            options=[
                SelectOptionDict(value=key, label=_PLATFORM_LABELS[key])
                for key in (*CONSOLE_PLATFORMS, *NINTENDO_PLATFORMS)
            ]
        )
    )
    return vol.Schema(fields)


def consoles_from_input(
    consoles: list[dict[str, str]], user_input: dict[str, Any]
) -> tuple[list[dict[str, str]], str | None]:
    """The consoles after the form, and an error key or None."""
    keep = set(user_input.get("keep", [c["entity_id"] for c in consoles]))
    out = [c for c in consoles if c["entity_id"] in keep]
    entity_id = str(user_input.get("entity_id") or "")
    person_id = str(user_input.get("person_id") or "")
    if not entity_id and not person_id:
        return out, None
    if not entity_id or not person_id:
        return out, "console_incomplete"
    if any(c["entity_id"] == entity_id for c in out):
        return out, "console_exists"
    # A player sensor of Nintendo Switch Parental Controls is a Nintendo console.
    source = "nintendo" if entity_id.startswith(SENSOR_PREFIX) else "psn"
    platform = str(user_input.get("platform") or "ps5")
    if platform not in (
        NINTENDO_PLATFORMS if source == "nintendo" else CONSOLE_PLATFORMS
    ):
        return out, "console_platform"
    new = {
        "entity_id": entity_id,
        "person_id": person_id,
        "platform": platform,
        "source": source,
    }
    return clean_consoles([*out, new]), None


def _psn_schema(
    accounts: list[dict[str, str]], persons: list[dict[str, Any]]
) -> vol.Schema:
    names = {p["person_id"]: str(p["name"]) for p in persons}
    fields: dict[Any, Any] = {}
    if accounts:
        keep = [
            SelectOptionDict(
                value=a["person_id"],
                label=" · ".join(
                    (names.get(a["person_id"], a["person_id"]), a["online_id"])
                ),
            )
            for a in accounts
        ]
        fields[vol.Optional("keep", default=[a["person_id"] for a in accounts])] = (
            SelectSelector(SelectSelectorConfig(options=keep, multiple=True))
        )
    fields[vol.Optional("person_id")] = SelectSelector(
        SelectSelectorConfig(
            options=[
                SelectOptionDict(value=p["person_id"], label=str(p["name"]))
                for p in persons
            ]
        )
    )
    fields[vol.Optional("npsso")] = TextSelector(
        TextSelectorConfig(type=TextSelectorType.PASSWORD)
    )
    return vol.Schema(fields)


async def async_psn_from_input(
    hass: HomeAssistant,
    accounts: list[dict[str, str]],
    tokens: Mapping[str, str],
    user_input: dict[str, Any],
) -> tuple[list[dict[str, str]], dict[str, str], str | None]:
    """The accounts and the tokens after the form, and an error key or None.

    A new token gets a sign-in first, so a wrong token never gets into the entry.
    """
    keep = set(user_input.get("keep", [a["person_id"] for a in accounts]))
    out = [a for a in accounts if a["person_id"] in keep]
    kept = {a["person_id"]: str(tokens.get(a["person_id"]) or "") for a in out}
    person_id = str(user_input.get("person_id") or "")
    npsso = str(user_input.get("npsso") or "").strip()
    if not person_id and not npsso:
        return out, kept, None
    if not person_id or not npsso:
        return out, kept, "psn_incomplete"
    try:
        online_id = await hass.async_add_executor_job(psn_client.check_token, npsso)
    except LibraryError as err:
        return (
            out,
            kept,
            ("invalid_npsso" if err.key == "psn_auth" else "psn_cannot_connect"),
        )
    out = [a for a in out if a["person_id"] != person_id]
    out.append({"person_id": person_id, "online_id": online_id})
    return clean_accounts(out), {**kept, person_id: npsso}, None


class LibraryOptionsFlow(OptionsFlow):
    """Change the currency, the IGDB keys, the consoles and the PSN accounts."""

    def __init__(self) -> None:
        self._options: dict[str, Any] = {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options form."""
        entry = self.config_entry
        errors: dict[str, str] = {}
        current = entry.options.get(CONF_CURRENCY) or (
            self.hass.config.currency or DEFAULT_CURRENCY
        )
        client_id = str(entry.data.get(CONF_IGDB_CLIENT_ID) or "")
        if user_input is not None:
            client_id = str(user_input.get(CONF_IGDB_CLIENT_ID) or "")
            currency = clean_currency(user_input.get(CONF_CURRENCY))
            if currency is None:
                errors[CONF_CURRENCY] = "invalid_currency"
            else:
                keys, error = await async_igdb_data(self.hass, user_input, entry.data)
                if error is None:
                    token, error = await async_scandex_data(
                        self.hass, user_input, entry.data
                    )
                if error is None:
                    data = {
                        k: v
                        for k, v in entry.data.items()
                        if k not in (*_IGDB_KEYS, CONF_SCANDEX_TOKEN)
                    }
                    if {**data, **keys, **token} != dict(entry.data):
                        self.hass.config_entries.async_update_entry(
                            entry, data={**data, **keys, **token}
                        )
                    self._options = {
                        CONF_CURRENCY: currency,
                        CONF_BARCODE_SOURCE: _source(user_input, entry.options),
                    }
                    return await self.async_step_consoles()
                errors["base"] = error
            current = str(user_input.get(CONF_CURRENCY) or current)
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(
                current,
                client_id,
                _source(user_input, entry.options),
                has_token=bool(entry.data.get(CONF_SCANDEX_TOKEN)),
            ),
            errors=errors,
        )

    async def async_step_consoles(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Keep, remove or add the consoles of the activity listener."""
        consoles = clean_consoles(self.config_entry.options.get(CONF_CONSOLES))
        errors: dict[str, str] = {}
        if user_input is not None:
            result, error = consoles_from_input(consoles, user_input)
            if error is None:
                self._options[CONF_CONSOLES] = result
                return await self.async_step_psn()
            errors["base"] = error
        return self.async_show_form(
            step_id="consoles",
            data_schema=_consoles_schema(consoles, people.persons(self.hass)),
            errors=errors,
        )

    async def async_step_psn(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Keep, remove or sign in the PSN accounts of the PSN sync."""
        entry = self.config_entry
        accounts = clean_accounts(entry.options.get(CONF_PSN_ACCOUNTS))
        tokens = dict(entry.data.get(CONF_PSN_NPSSO) or {})
        errors: dict[str, str] = {}
        if user_input is not None:
            result, new_tokens, error = await async_psn_from_input(
                self.hass, accounts, tokens, user_input
            )
            if error is None:
                if new_tokens != tokens:
                    data = {k: v for k, v in entry.data.items() if k != CONF_PSN_NPSSO}
                    if new_tokens:
                        data[CONF_PSN_NPSSO] = new_tokens
                    self.hass.config_entries.async_update_entry(entry, data=data)
                return self.async_create_entry(
                    data=merge_flow_input(
                        entry, {**self._options, CONF_PSN_ACCOUNTS: result}
                    )
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="psn",
            data_schema=_psn_schema(accounts, people.persons(self.hass)),
            errors=errors,
            description_placeholders={"sso_url": PSN_SSO_URL},
        )
