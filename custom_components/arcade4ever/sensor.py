"""Sensor platform for arcade4ever."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import Arcade4EverCoordinator

# HA state column is limited to 255 chars — names + games can blow past
# that with many concurrent players, so truncate consistently.
_STATE_MAX = 250
_EMPTY = "—"


def _truncate(s: str) -> str:
    return s if len(s) <= _STATE_MAX else s[: _STATE_MAX - 1] + "…"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: Arcade4EverCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            PlayersInGameSensor(coordinator, entry),
            LoggedInUsersSensor(coordinator, entry),
            TopScoreTodaySensor(coordinator, entry),
            LastHighscoreBeatSensor(coordinator, entry),
            LastShoutSensor(coordinator, entry),
        ]
    )


class _Base(CoordinatorEntity[Arcade4EverCoordinator], SensorEntity):
    """Shared base — wires unique_id, device_info, and the coordinator."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: Arcade4EverCoordinator,
        entry: ConfigEntry,
        key: str,
    ) -> None:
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


class PlayersInGameSensor(_Base):
    """Who is actively playing a game right now (open session + heartbeat)."""

    _attr_name = "Players In Game"
    _attr_icon = "mdi:gamepad-variant"

    def __init__(self, c, e):
        super().__init__(c, e, "active_players")

    @property
    def native_value(self) -> str:
        items = self._items("active_players")
        if not items:
            return _EMPTY
        parts = []
        for it in items:
            name = (it.get("name") or "?").strip()
            game = (it.get("game_title") or it.get("game_slug") or "").strip()
            parts.append(f"{name} ({game})" if game else name)
        return _truncate(", ".join(parts))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("active_players")
        return {
            "count": len(items),
            "players": items,
            "window_minutes": self._payload("active_players").get("window_minutes"),
            "summary": "Users currently in an open game session.",
        }


class LoggedInUsersSensor(_Base):
    """Users with an active login session (may not be playing)."""

    _attr_name = "Logged In Users"
    _attr_icon = "mdi:account-multiple"

    def __init__(self, c, e):
        super().__init__(c, e, "online_users")

    @property
    def native_value(self) -> str:
        items = self._items("online_users")
        if not items:
            return _EMPTY
        names = [(it.get("name") or "?").strip() for it in items]
        return _truncate(", ".join(names))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("online_users")
        return {
            "count": len(items),
            "users": items,
            "window_minutes": self._payload("online_users").get("window_minutes"),
            "summary": "Users logged in to arcade4ever.net (session active).",
        }


class TopScoreTodaySensor(_Base):
    """Highest single score recorded today, with player + game in state."""

    _attr_name = "Top Score Today"
    _attr_icon = "mdi:trophy"

    def __init__(self, c, e):
        super().__init__(c, e, "highscores_today")

    @property
    def native_value(self) -> str:
        items = self._items("highscores_today")
        if not items:
            return _EMPTY
        top = items[0]
        name = (top.get("name") or "?").strip()
        game = (top.get("game_title") or top.get("game_slug") or "?").strip()
        score = int(top.get("score") or 0)
        return _truncate(f"{name} — {game} ({score:,})".replace(",", "."))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("highscores_today")
        top = items[0] if items else {}
        return {
            "top_player": top.get("name"),
            "top_game": top.get("game_title"),
            "top_game_slug": top.get("game_slug"),
            "top_score": top.get("score"),
            "top_achieved_at": top.get("achieved_at"),
            "scores": items,
            "count": len(items),
        }


class LastHighscoreBeatSensor(_Base):
    """The most recent personal-best event (player set a new PB)."""

    _attr_name = "Last Highscore Beat"
    _attr_icon = "mdi:medal"

    def __init__(self, c, e):
        super().__init__(c, e, "highscore_beats")

    @property
    def native_value(self) -> str:
        items = self._items("highscore_beats")
        if not items:
            return _EMPTY
        first = items[0]
        name = (first.get("name") or "?").strip()
        game = (first.get("game_title") or first.get("game_slug") or "?").strip()
        return _truncate(f"{name} — {game}")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("highscore_beats")
        first = items[0] if items else {}
        return {
            "player": first.get("name"),
            "game": first.get("game_title"),
            "game_slug": first.get("game_slug"),
            "beaten_at": first.get("beaten_at"),
            "events": items,
            "count": len(items),
        }


class LastShoutSensor(_Base):
    """The newest non-system shout."""

    _attr_name = "Last Shout"
    _attr_icon = "mdi:chat"

    def __init__(self, c, e):
        super().__init__(c, e, "recent_shouts")

    @property
    def native_value(self) -> str:
        items = self._items("recent_shouts")
        if not items:
            return _EMPTY
        first = items[0]
        author = (first.get("author") or "?").strip()
        msg = (first.get("message") or "").strip()
        return _truncate(f"{author}: {msg}" if msg else author)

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
