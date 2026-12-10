"""Controlling the Minecraft server process and its Fabric/Minecraft install."""
import re
import shutil
import subprocess
import time
from pathlib import Path

from . import config, http, rcon

ROLLBACK_DIR = config.STATE_DIR / "rollback"
LAUNCH_FILES = ["fabric-server-launch.jar", "server.jar", "fabric-server-launcher.properties"]


def systemctl(*args, check=True):
    return subprocess.run(["sudo", "systemctl", *args], check=check, capture_output=True, text=True)


def is_active():
    return systemctl("is-active", config.SERVICE, check=False).stdout.strip() == "active"


def n_restarts():
    out = systemctl("show", config.SERVICE, "-p", "NRestarts", "--value", check=False).stdout.strip()
    return int(out or 0)


def stop():
    systemctl("stop", config.SERVICE)


def start_and_wait(timeout=900):
    """Start the server and wait until it reports Done and answers RCON. Returns (ok, reason)."""
    log = config.SERVER_DIR / "logs" / "latest.log"
    old_inode = log.stat().st_ino if log.exists() else None
    systemctl("start", config.SERVICE)
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(5)
        if n_restarts() > 0:
            return False, "server crashed during startup (systemd restarted it)"
        if not is_active():
            return False, "server process exited during startup"
        if not log.exists() or log.stat().st_ino == old_inode:
            continue
        if "Done (" in log.read_text(errors="replace"):
            try:
                rcon.command("list")
                return True, "ok"
            except Exception as e:
                return False, f"server says Done but RCON failed: {e}"
    return False, f"server did not finish starting within {timeout // 60} minutes"


def log_tail(lines=40):
    log = config.SERVER_DIR / "logs" / "latest.log"
    if not log.exists():
        return ""
    return "\n".join(log.read_text(errors="replace").splitlines()[-lines:])


def java_major():
    out = subprocess.run(["java", "-version"], capture_output=True, text=True).stderr
    m = re.search(r'version "(\d+)', out)
    return int(m.group(1)) if m else 0


def required_java(mc_version):
    manifest = http.get_json("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")
    entry = next((v for v in manifest["versions"] if v["id"] == mc_version), None)
    if not entry:
        raise ValueError(f"Minecraft {mc_version} not found in Mojang's version manifest")
    return http.get_json(entry["url"]).get("javaVersion", {}).get("majorVersion", 0)


def install_fabric(mc_version, loader_version):
    """Run the official Fabric installer to (re)generate the server launcher for a new MC/loader."""
    installers = http.get_json("https://meta.fabricmc.net/v2/versions/installer")
    inst = next(i for i in installers if i.get("stable"))
    jar = config.STATE_DIR / f"fabric-installer-{inst['version']}.jar"
    if not jar.exists():
        jar.write_bytes(http.request(inst["url"], timeout=120))
    res = subprocess.run(
        [
            "java", "-jar", str(jar), "server",
            "-dir", str(config.SERVER_DIR),
            "-mcversion", mc_version,
            "-loader", loader_version,
            "-downloadMinecraft",
        ],
        capture_output=True,
        text=True,
        timeout=900,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Fabric installer failed:\n{res.stdout[-1500:]}\n{res.stderr[-1500:]}")


def snapshot():
    """Save mods + launcher files so a failed update can be undone."""
    if ROLLBACK_DIR.exists():
        shutil.rmtree(ROLLBACK_DIR)
    (ROLLBACK_DIR / "mods").mkdir(parents=True)
    for jar in (config.SERVER_DIR / "mods").glob("*.jar"):
        shutil.copy2(jar, ROLLBACK_DIR / "mods" / jar.name)
    for name in LAUNCH_FILES:
        src = config.SERVER_DIR / name
        if src.exists():
            shutil.copy2(src, ROLLBACK_DIR / name)
    managed = config.STATE_DIR / "managed-files.json"
    if managed.exists():
        shutil.copy2(managed, ROLLBACK_DIR / "managed-files.json")


def restore_snapshot():
    mods = config.SERVER_DIR / "mods"
    for jar in mods.glob("*.jar"):
        jar.unlink()
    for jar in (ROLLBACK_DIR / "mods").glob("*.jar"):
        shutil.copy2(jar, mods / jar.name)
    for name in LAUNCH_FILES + ["managed-files.json"]:
        src = ROLLBACK_DIR / name
        if src.exists():
            dest = config.STATE_DIR / name if name == "managed-files.json" else config.SERVER_DIR / name
            shutil.copy2(src, dest)


def backup(label):
    """Run backup.sh with a label; returns the archive path."""
    res = subprocess.run([str(config.BACKUP_SCRIPT), label], capture_output=True, text=True, timeout=1800)
    if res.returncode != 0:
        raise RuntimeError(f"backup failed: {res.stderr[-800:]}")
    m = re.search(r"Backup complete: (\S+)", res.stdout)
    if not m:
        raise RuntimeError(f"backup output not understood: {res.stdout[-300:]}")
    return config.BACKUP_DIR / m.group(1)


def restore_world(archive: Path):
    """Move the current world aside and extract the backup. Server must be stopped."""
    world = config.SERVER_DIR / "world"
    if world.exists():
        world.rename(config.SERVER_DIR / f"world.failed-update-{time.strftime('%Y%m%d-%H%M%S')}")
    subprocess.run(["tar", "-xzf", str(archive), "-C", str(config.SERVER_DIR)], check=True)
