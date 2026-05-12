"""Sensor platform for arcade4ever."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import Arcade4EverCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: Arcade4EverCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            ActivePlayersSensor(coordinator, entry),
            OnlineUsersSensor(coordinator, entry),
            TopScoreTodaySensor(coordinator, entry),
            LastHighscoreBeatSensor(coordinator, entry),
            LastShoutSensor(coordinator, entry),
        ]
    )


class _Base(CoordinatorEntity[Arcade4EverCoordinator], SensorEntity):
    """Shared base — wires unique_id, device_info, and the coordinator."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: Arcade4EverCoordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "arcade4ever",
            "manufacturer": "arcade4ever.net",
            "model": "Public API",
            "configuration_url": "https://arcade4ever.net/",
        }

    def _payload(self, endpoint: str) -> dict[str, Any]:
        return (self.coordinator.data or {}).get(endpoint, {}) or {}

    def _items(self, endpoint: str) -> list[dict[str, Any]]:
        p = self._payload(endpoint)
        data = p.get("data")
        if isinstance(data, list):
            return data
        # online_users wraps {"count": N, "users": [...]} inside data.
        if isinstance(data, dict) and isinstance(data.get("users"), list):
            return data["users"]
        return []


class ActivePlayersSensor(_Base):
    _attr_name = "Active Players"
    _attr_icon = "mdi:gamepad-variant"

    def __init__(self, c, e):
        super().__init__(c, e, "active_players")

    @property
    def native_value(self) -> int:
        return len(self._items("active_players"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("active_players")
        return {
            "count": len(items),
            "players": items,
            "window_minutes": self._payload("active_players").get("window_minutes"),
        }


class OnlineUsersSensor(_Base):
    _attr_name = "Online Users"
    _attr_icon = "mdi:account-multiple"

    def __init__(self, c, e):
        super().__init__(c, e, "online_users")

    @property
    def native_value(self) -> int:
        p = self._payload("online_users")
        data = p.get("data") or {}
        if isinstance(data, dict) and "count" in data:
            return int(data["count"])
        return len(self._items("online_users"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "users": self._items("online_users"),
            "window_minutes": self._payload("online_users").get("window_minutes"),
        }


class TopScoreTodaySensor(_Base):
    _attr_name = "Top Score Today"
    _attr_icon = "mdi:trophy"

    def __init__(self, c, e):
        super().__init__(c, e, "highscores_today")

    @property
    def native_value(self) -> int | None:
        items = self._items("highscores_today")
        if not items:
            return None
        # The endpoint already orders by score DESC.
        return int(items[0].get("score") or 0)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("highscores_today")
        top = items[0] if items else {}
        return {
            "top_player": top.get("name"),
            "top_game": top.get("game_title"),
            "top_game_slug": top.get("game_slug"),
            "top_achieved_at": top.get("achieved_at"),
            "scores": items,
            "count": len(items),
        }


class LastHighscoreBeatSensor(_Base):
    _attr_name = "Last Highscore Beat"
    _attr_icon = "mdi:medal"

    def __init__(self, c, e):
        super().__init__(c, e, "highscore_beats")

    @property
    def native_value(self) -> str | None:
        items = self._items("highscore_beats")
        if not items:
            return None
        first = items[0]
        name = first.get("name") or "?"
        game = first.get("game_title") or first.get("game_slug") or "?"
        return f"{name} — {game}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("highscore_beats")
        first = items[0] if items else {}
        return {
            "player": first.get("name"),
            "game": first.get("game_title"),
            "game_slug": first.get("game_slug"),
            "score": first.get("score"),
            "beat_at": first.get("created_at") or first.get("achieved_at"),
            "events": items,
            "count": len(items),
        }


class LastShoutSensor(_Base):
    _attr_name = "Last Shout"
    _attr_icon = "mdi:chat"

    def __init__(self, c, e):
        super().__init__(c, e, "recent_shouts")

    @property
    def native_value(self) -> str | None:
        items = self._items("recent_shouts")
        if not items:
            return None
        first = items[0]
        author = first.get("author") or "?"
        msg = (first.get("message") or "").strip()
        # HA state column truncates around 255 chars; trim message preview.
        if len(msg) > 200:
            msg = msg[:197] + "…"
        return f"{author}: {msg}" if msg else author

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("recent_shouts")
        first = items[0] if items else {}
        return {
            "author": first.get("author"),
            "message": first.get("message"),
            "created_at": first.get("created_at"),
            "shouts": items,
            "count": len(items),
        }
