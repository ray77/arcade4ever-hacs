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

# Cap for the "Logged In Users" state string. Beyond this we show
# the first N names then "+M more" so HA's state column doesn't
# overflow and the dashboard stays readable. Server doesn't filter
# admins (only is_banned), so admin99 etc. appear when logged in.
_LOGGED_IN_NAME_CAP = 10


def _truncate(s: str) -> str:
    return s if len(s) <= _STATE_MAX else s[: _STATE_MAX - 1] + "…"


def _fmt_int(n: int) -> str:
    """German-style thousand separator (dots)."""
    return f"{n:,}".replace(",", ".")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: Arcade4EverCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [
        PlayersInGameSensor(coordinator, entry),
        PlayersInGameCountSensor(coordinator, entry),
        LoggedInUsersSensor(coordinator, entry),
        LoggedInUsersCountSensor(coordinator, entry),
        TopBeaterTodaySensor(coordinator, entry),
        LastHighscoreBeatSensor(coordinator, entry),
        LastShoutSensor(coordinator, entry),
    ]
    # Top 1..5 from the global leaderboard. Fresh unique_ids — these
    # are new in 0.3.0 so HA registers them as never-seen entities.
    for idx in range(1, 6):
        entities.append(TopPlayerSensor(coordinator, entry, idx))
    async_add_entities(entities)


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
    """Users with an active login session (may not be playing).

    The state caps at the first N names and appends "+M more" if the
    full list is longer, so it stays under HA's 255-char limit even
    when 30+ users are logged in. Full list is still in attributes.
    """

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
        if len(names) <= _LOGGED_IN_NAME_CAP:
            return _truncate(", ".join(names))
        head = names[:_LOGGED_IN_NAME_CAP]
        extra = len(names) - _LOGGED_IN_NAME_CAP
        return _truncate(", ".join(head) + f" +{extra} more")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("online_users")
        return {
            "count": len(items),
            "users": items,
            "window_minutes": self._payload("online_users").get("window_minutes"),
            "summary": "Users logged in to arcade4ever.net (session active).",
        }


class LoggedInUsersCountSensor(_Base):
    """Pure numeric count of currently logged-in users.

    Companion to LoggedInUsersSensor — that one's state is the name
    list (capped + truncated), this one is the raw integer so it can
    drive numeric automations, gauges, statistics graphs etc.
    """

    _attr_name = "Logged In Users Count"
    _attr_icon = "mdi:counter"
    _attr_native_unit_of_measurement = "users"

    def __init__(self, c, e):
        super().__init__(c, e, "online_users_count")

    @property
    def native_value(self) -> int:
        return len(self._items("online_users"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "window_minutes": self._payload("online_users").get("window_minutes"),
        }


class PlayersInGameCountSensor(_Base):
    """Pure numeric count of users currently in an open game session."""

    _attr_name = "Players In Game Count"
    _attr_icon = "mdi:counter"
    _attr_native_unit_of_measurement = "players"
    # state_class deliberately omitted: HA's "measurement" class triggers
    # 5-minute mean aggregation + smoothed line chart with min/max bands,
    # which is wrong for a discrete user count. Without state_class the
    # history card renders raw step changes — what we actually want.
    _attr_state_class = "measurement"

    def __init__(self, c, e):
        super().__init__(c, e, "active_players_count")

    @property
    def native_value(self) -> int:
        return len(self._items("active_players"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "window_minutes": self._payload("active_players").get("window_minutes"),
        }


class TopBeaterTodaySensor(_Base):
    """Top user by number of personal-best events posted today.

    Replaces 0.2.x's TopScoreToday. Fresh unique_id key so HA does
    not restore stale state from the previous sensor.
    """

    _attr_name = "Top Beater Today"
    _attr_icon = "mdi:medal"

    def __init__(self, c, e):
        super().__init__(c, e, "top_beater_today")

    @property
    def native_value(self) -> str:
        items = self._items("top_beaters_today")
        if not items:
            return _EMPTY
        top = items[0]
        name = (top.get("name") or "?").strip()
        beats = int(top.get("beats_today") or 0)
        return _truncate(f"{name} ({beats} beats)")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("top_beaters_today")
        top = items[0] if items else {}
        return {
            "top_user": top.get("name"),
            "top_beats": top.get("beats_today"),
            "leaderboard": items,
            "count": len(items),
            "summary": "Users ranked by count of new personal bests today.",
        }


class LastHighscoreBeatSensor(_Base):
    """The most recent personal-best event (player set a new PB).

    State now includes the score: `Loser — Galaga (12.345)`. Score
    comes from the API (PB at the moment the shout fired).
    """

    _attr_name = "Last Highscore Beat"
    _attr_icon = "mdi:medal-outline"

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
        score = first.get("score")
        if score is None:
            return _truncate(f"{name} — {game}")
        try:
            score_int = int(score)
        except (TypeError, ValueError):
            return _truncate(f"{name} — {game}")
        return _truncate(f"{name} — {game} ({_fmt_int(score_int)})")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items("highscore_beats")
        first = items[0] if items else {}
        return {
            "player": first.get("name"),
            "game": first.get("game_title"),
            "game_slug": first.get("game_slug"),
            "score": first.get("score"),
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


# ---------------------------------------------------------------------------
# Global leaderboard top 1..5
# ---------------------------------------------------------------------------

# Icons per rank — gold trophy at #1, then numbered medallions for 2–5.
_TOP_ICONS = {
    1: "mdi:trophy",
    2: "mdi:numeric-2-circle",
    3: "mdi:numeric-3-circle",
    4: "mdi:numeric-4-circle",
    5: "mdi:numeric-5-circle",
}


class TopPlayerSensor(_Base):
    """One slot of the global top 5.

    State: `Daukel — 88 (46 plays)` (name — rating (plays)).
    Attributes carry the full payload row.
    """

    def __init__(self, coordinator, entry, rank: int):
        super().__init__(coordinator, entry, f"top_player_{rank}")
        self._rank = rank
        self._attr_name = f"Top Player #{rank}"
        self._attr_icon = _TOP_ICONS.get(rank, "mdi:medal-outline")

    def _row(self) -> dict[str, Any]:
        items = self._items("top_players")
        # Server already sorts by overall_rank_score DESC and caps at limit.
        # We index by list position (1-based) rather than by row["rank"] so
        # we always fill slots 1..5 contiguously even if a rank is missing.
        idx = self._rank - 1
        return items[idx] if 0 <= idx < len(items) else {}

    @property
    def native_value(self) -> str:
        row = self._row()
        if not row:
            return _EMPTY
        name = (row.get("name") or "?").strip()
        try:
            rating = int(row.get("rating") or 0)
        except (TypeError, ValueError):
            rating = 0
        try:
            plays = int(row.get("plays") or 0)
        except (TypeError, ValueError):
            plays = 0
        return _truncate(f"{name} — {rating} ({plays} plays)")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        row = self._row()
        return {
            "rank": row.get("rank"),
            "user_id": row.get("user_id"),
            "name": row.get("name"),
            "rating": row.get("rating"),
            "plays": row.get("plays"),
            "games_qualified": row.get("games_qualified"),
            "favorite_game": row.get("favorite_game"),
            "badge_tier": row.get("badge_tier"),
        }
