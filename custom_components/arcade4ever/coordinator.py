"""DataUpdateCoordinator for arcade4ever."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    BASE_URL,
    CONF_BASE_URL,
    CONF_SECRET,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    ENDPOINTS,
)

_LOGGER = logging.getLogger(__name__)


class Arcade4EverCoordinator(DataUpdateCoordinator):
    """Polls all five public endpoints in parallel each cycle."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._entry = entry
        self._secret: str = entry.data.get(CONF_SECRET, "") or ""
        self._base_url: str = (entry.data.get(CONF_BASE_URL) or BASE_URL).rstrip("/")
        self._session = async_get_clientsession(hass)
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )

    async def _fetch(self, endpoint: str) -> dict[str, Any]:
        params: dict[str, str] = {}
        if self._secret:
            params["secret"] = self._secret
        url = f"{self._base_url}/{endpoint}.php"
        try:
            async with asyncio.timeout(15):
                async with self._session.get(url, params=params) as resp:
                    resp.raise_for_status()
                    payload = await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise UpdateFailed(f"{endpoint}: {err}") from err

        if not isinstance(payload, dict) or not payload.get("success"):
            raise UpdateFailed(f"{endpoint}: bad payload {payload!r}")
        return payload

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        results = await asyncio.gather(
            *(self._fetch(ep) for ep in ENDPOINTS), return_exceptions=True
        )
        out: dict[str, dict[str, Any]] = {}
        for ep, res in zip(ENDPOINTS, results):
            if isinstance(res, Exception):
                _LOGGER.warning("arcade4ever %s failed: %s", ep, res)
                # Keep the last good value if we have one, else empty.
                out[ep] = (self.data or {}).get(ep, {"success": False, "data": []})
            else:
                out[ep] = res
        return out
