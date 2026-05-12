# arcade4ever HACS Integration

Home Assistant integration for [arcade4ever.net](https://arcade4ever.net/) — exposes
live arcade stats as sensors.

## Sensors

| Entity | State | Attributes |
|---|---|---|
| `sensor.arcade4ever_active_players` | count of currently active players (15 min window) | `players[]`, `window_minutes` |
| `sensor.arcade4ever_online_users` | count of logged-in users (5 min window) | `users[]`, `window_minutes` |
| `sensor.arcade4ever_top_score_today` | top score achieved today | `top_player`, `top_game`, `scores[]` |
| `sensor.arcade4ever_last_highscore_beat` | latest "new personal best" event | `player`, `game`, `score`, `beat_at`, `events[]` |
| `sensor.arcade4ever_last_shout` | author + message of newest shout (system messages excluded) | `author`, `message`, `created_at`, `shouts[]` |

## Installation via HACS

1. HACS → ⋮ → Custom repositories → add `https://github.com/ray77/arcade4ever-hacs` as **Integration**.
2. Install **arcade4ever** from the HACS list.
3. Restart Home Assistant.
4. **Settings → Devices & Services → Add Integration → arcade4ever**.
5. Enter the admin API secret (find it at `https://arcade4ever.net/admin/api_settings.php`). That's the only field.

## Manual install

Copy `custom_components/arcade4ever/` into `<config>/custom_components/` and restart HA. Then add via UI as above.

## API used

Read-only public endpoints under `https://arcade4ever.net/api/public/`:

- `active_players.php`
- `online_users.php`
- `highscores_today.php`
- `highscore_beats.php`
- `recent_shouts.php`

The secret unmasks player names site-wide. Without it, names come back as `L***r` etc. — sensors still work, just masked.

## License

MIT
