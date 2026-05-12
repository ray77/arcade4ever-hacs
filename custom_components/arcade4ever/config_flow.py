"""Config flow for arcade4ever — single-field secret prompt."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import BASE_URL, CONF_BASE_URL, CONF_SECRET, DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_SECRET): str,
    }
)


class Arcade4EverConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """User-driven setup. Asks only for the secret."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            secret = (user_input.get(CONF_SECRET) or "").strip()
            base_url = BASE_URL  # fixed; advanced override possible later

            # Guard against duplicate installs — single instance only.
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()

            ok, reason = await self._probe(base_url, secret)
            if not ok:
                errors["base"] = reason
            else:
                return self.async_create_entry(
                    title="arcade4ever",
                    data={CONF_SECRET: secret, CONF_BASE_URL: base_url},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_SCHEMA,
            errors=errors,
        )

    async def _probe(self, base_url: str, secret: str) -> tuple[bool, str]:
        """Hit recent_shouts.php once to validate connectivity + secret."""
        session = async_get_clientsession(self.hass)
        params = {"secret": secret} if secret else {}
        url = f"{base_url.rstrip('/')}/recent_shouts.php"
        try:
            async with asyncio.timeout(15):
                async with session.get(url, params=params) as resp:
                    if resp.status != 200:
                        return False, "cannot_connect"
                    payload = await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            _LOGGER.warning("probe failed: %s", err)
            return False, "cannot_connect"

        if not isinstance(payload, dict) or not payload.get("success"):
            return False, "cannot_connect"
        return True, ""
