"""Constants for the arcade4ever integration."""

DOMAIN = "arcade4ever"

# Base URL for the public API. The site lives at arcade4ever.net and
# exposes the read-only endpoints under /api/public/. The admin secret
# (configured at /admin/api_settings.php) unmasks usernames.
BASE_URL = "https://arcade4ever.net/api/public"

CONF_SECRET = "secret"
CONF_BASE_URL = "base_url"

# Poll interval in seconds. The endpoints are cheap (no caching, JSON
# only, capped at 100 rows each) so 60s gives a near-realtime feel
# without hammering the OVH shared host.
DEFAULT_SCAN_INTERVAL = 60

ENDPOINTS = (
    "active_players",
    "highscores_today",
    "highscore_beats",
    "online_users",
    "recent_shouts",
    "top_beaters_today",
    "top_players",
)

ATTR_LAST_UPDATE = "last_update"
ATTR_ITEMS = "items"
ATTR_COUNT = "count"
