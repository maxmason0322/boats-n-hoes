"""Paths and settings. Secrets live in ~/.config/boats-n-hoes/env (KEY=VALUE, chmod 600)."""
import os
from pathlib import Path

HOME = Path.home()
SERVER_DIR = Path(os.environ.get("MC_SERVER_DIR", HOME / "minecraft-server"))
STATE_DIR = Path(os.environ.get("BNH_STATE_DIR", HOME / ".local/state/boats-n-hoes"))
ENV_FILE = Path(os.environ.get("BNH_ENV_FILE", HOME / ".config/boats-n-hoes/env"))
BACKUP_SCRIPT = SERVER_DIR / "backup.sh"
BACKUP_DIR = HOME / "minecraft-backups"
SERVICE = "minecraft.service"

REPO = "maxmason0322/boats-n-hoes"
PROJECT_OWNER = "maxmason0322"
PACK_SUBDIR = "pack"


def _load_env_file():
    values = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip().strip('"').strip("'")
    return values


_ENV = None


def get(key, default=None):
    global _ENV
    if _ENV is None:
        _ENV = _load_env_file()
    return os.environ.get(key) or _ENV.get(key) or default
