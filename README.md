<p align="center">
  <img src=".brand/icon.png" alt="arcade4ever" width="160" height="160">
</p>

# arcade4ever HACS Integration

Home Assistant integration for [arcade4ever.net](https://arcade4ever.net/) — exposes
live arcade stats as sensors.

## Sensors

| Entity | State | Attributes |
|---|---|---|
| `sensor.arcade4ever_players_in_game` | comma-joined `Name (Game)` of players in an open game session (15 min window), or `—` | `count`, `players[]`, `window_minutes` |
| `sensor.arcade4ever_logged_in_users` | comma-joined names of users with an active login session (5 min window), or `—` | `count`, `users[]`, `window_minutes` |
| `sensor.arcade4ever_top_score_today` | `Player — Game (score)` for the day's top score | `top_player`, `top_game`, `top_score`, `top_achieved_at`, `scores[]` |
| `sensor.arcade4ever_last_highscore_beat` | `Player — Game` for the latest personal-best event | `player`, `game`, `beaten_at`, `events[]` |
| `sensor.arcade4ever_last_shout` | `Author: Message` of the newest shout (system messages excluded) | `author`, `message`, `created_at`, `shouts[]` |

**Players In Game** vs **Logged In Users** are different: the first requires an open `game_sessions` row + heartbeat (actually playing); the second only requires a live login cookie (could be reading the leaderboard).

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
