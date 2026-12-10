# Boats 'N Hoes

Automation for our Fabric Minecraft server on a Raspberry Pi:

- **Mod pack** (`pack/`): a [packwiz](https://packwiz.infra.link/) pack. It's the single source of truth for
  which mods the server and players run. Every mod comes from Modrinth, pinned by hash.
- **Automatic updates.** A nightly GitHub Action finds new mods, Fabric loader or Minecraft versions and pushes
  them to the `staging` branch. The Pi tests `staging` on the real server and promotes it to `main` only if
  the server boots cleanly. Otherwise it rolls back and alerts Discord.
- **Players** use a Prism Launcher instance that syncs `main` on every launch. See **[docs/players.md](docs/players.md)**.
- **Task board.** Players type `!task …` in game chat to manage GitHub Issues on a Projects board.

```
 GitHub Action (02:00)              Raspberry Pi (04:30, bnh-update)          Players (Prism)
 ─────────────────────              ───────────────────────────────           ───────────────
 packwiz update ──► staging ──────► backup → stop → install → boot test
                                     ├─ ok:   fast-forward main ───────────► sync on launch
                                     └─ fail: roll back + Discord alert + GitHub issue
```

Minecraft version upgrades (e.g. 26.3 → 26.4) happen automatically once Fabric and **every** mod in the pack
supports the new version. The Pi announces it in Discord and waits about a day before upgrading. The world is
backed up first and restored if the upgrade fails.

## Layout

| Path | What |
|---|---|
| `pack/` | packwiz pack (`pack.toml`, `index.toml`, `mods/*.pw.toml`) |
| `server/bin/mc` | RCON console: `mc list`, `mc say hi`, `mc whitelist add name` |
| `server/bin/bnh-update` | Nightly updater (`--dry-run`, `--now`, `--retry`, `--seed`) |
| `server/bin/bnh-taskbot` | `!task` chat commands → GitHub Issues + Projects |
| `server/lib/bnh/` | Shared Python (stdlib only) |
| `server/systemd/` | Units: server, RCON firewall, updater timer, task bot |
| `server/backup.sh` | Daily world backup (cron 04:00), also used before updates |
| `tools/` | Used by GitHub Actions: pack updater, Prism instance builder |

## Pi operations

```sh
mc list                                   # who's online
sudo systemctl restart minecraft          # clean restart (saves the world)
journalctl -u bnh-update -n 100           # last updater run
~/minecraft-automation/bin/bnh-update --dry-run   # what would update tonight
journalctl -u bnh-taskbot -f              # watch the task bot
```

Deploying changes from this repo to the Pi:

```sh
rsync -a --delete server/ 10.0.0.205:minecraft-automation/
```

Secrets live **only** on the Pi in `~/.config/boats-n-hoes/env` (chmod 600), never in this repo:

```
GITHUB_TOKEN=...            # classic PAT, scopes: public_repo, project
GITHUB_PROJECT_NUMBER=...   # the task board's project number
DISCORD_WEBHOOK_URL=...     # webhook for the updates channel
```

## Adding or removing a mod

```sh
cd pack
packwiz modrinth add <slug>      # then set side = "client" | "server" | "both" in mods/<slug>.pw.toml if needed
packwiz remove <slug>
packwiz refresh
git commit -am "Add <mod>" && git push   # the Pi applies it at 04:30 (or run bnh-update on the Pi now)
```
