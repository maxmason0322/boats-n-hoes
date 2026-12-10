"""Read a packwiz pack from GitHub at a fixed commit and sync its server-side files.

Only files this tool installed (tracked in managed-files.json) are ever deleted, so a jar
dropped into mods/ by hand is left alone (and reported).
"""
import hashlib
import json
import os
import posixpath
import shutil
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

from . import config, http

SERVER_SIDES = {"server", "both"}
MANAGED_FILE = config.STATE_DIR / "managed-files.json"


def _hash(data_or_path, algo):
    if algo not in {"sha1", "sha256", "sha512", "md5"}:
        raise ValueError(f"unsupported hash format {algo}")
    h = hashlib.new(algo)
    if isinstance(data_or_path, (bytes, bytearray)):
        h.update(data_or_path)
    else:
        with open(data_or_path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    return h.hexdigest()


@dataclass
class PackFile:
    name: str
    path: str  # relative to the game/server dir, e.g. mods/lithium-fabric-0.26.5+mc26.3.jar
    side: str
    url: str
    hash_format: str
    hash: str


class Pack:
    def __init__(self, ref, repo=config.REPO):
        self.ref = ref
        self.base = f"https://raw.githubusercontent.com/{repo}/{ref}/{config.PACK_SUBDIR}/"
        self.meta = None
        self.files = []

    def _fetch(self, rel):
        return http.request(self.base + rel)

    def load(self):
        self.meta = tomllib.loads(self._fetch("pack.toml").decode())
        idx_info = self.meta["index"]
        raw_index = self._fetch(idx_info["file"])
        if _hash(raw_index, idx_info["hash-format"]) != idx_info["hash"]:
            raise ValueError("index.toml hash mismatch")
        index = tomllib.loads(raw_index.decode())
        idx_dir = posixpath.dirname(idx_info["file"])
        for entry in index.get("files", []):
            rel = posixpath.normpath(posixpath.join(idx_dir, entry["file"]))
            raw = self._fetch(rel)
            if _hash(raw, entry.get("hash-format", index["hash-format"])) != entry["hash"]:
                raise ValueError(f"{rel} hash mismatch")
            if entry.get("metafile"):
                m = tomllib.loads(raw.decode())
                dest = posixpath.join(posixpath.dirname(rel), m["filename"])
                self.files.append(
                    PackFile(
                        name=m["name"],
                        path=dest,
                        side=m.get("side", "both"),
                        url=m["download"]["url"],
                        hash_format=m["download"]["hash-format"],
                        hash=m["download"]["hash"],
                    )
                )
            # Non-metafile entries (configs etc.) are client-oriented for now; not synced to the server.
        return self

    @property
    def minecraft(self):
        return self.meta["versions"]["minecraft"]

    @property
    def loader(self):
        return self.meta["versions"].get("fabric")

    def server_files(self):
        return [f for f in self.files if f.side in SERVER_SIDES]


def _safe_dest(server_dir, rel):
    dest = (server_dir / rel).resolve()
    if not str(dest).startswith(str(server_dir.resolve()) + os.sep):
        raise ValueError(f"refusing to write outside server dir: {rel}")
    return dest


def load_managed():
    if MANAGED_FILE.exists():
        return set(json.loads(MANAGED_FILE.read_text()))
    return None


def save_managed(paths):
    MANAGED_FILE.parent.mkdir(parents=True, exist_ok=True)
    MANAGED_FILE.write_text(json.dumps(sorted(paths), indent=2))


@dataclass
class Plan:
    download: list
    remove: list
    unchanged: list
    unmanaged: list  # jars in mods/ that the pack doesn't know about and we didn't install

    @property
    def empty(self):
        return not self.download and not self.remove


def plan(pack, server_dir=config.SERVER_DIR):
    desired = {f.path: f for f in pack.server_files()}
    managed = load_managed()
    if managed is None:
        managed = set()
    download, unchanged = [], []
    for rel, f in desired.items():
        dest = _safe_dest(server_dir, rel)
        if dest.exists() and _hash(dest, f.hash_format) == f.hash:
            unchanged.append(rel)
        else:
            download.append(f)
    remove = sorted(rel for rel in managed - set(desired) if (server_dir / rel).exists())
    unmanaged = sorted(
        f"mods/{p.name}"
        for p in (server_dir / "mods").glob("*.jar")
        if f"mods/{p.name}" not in desired and f"mods/{p.name}" not in managed
    )
    return Plan(download, remove, unchanged, unmanaged)


def apply(p, pack, server_dir=config.SERVER_DIR):
    """Download + verify everything first, then swap files in. Raises before touching anything on failure."""
    with tempfile.TemporaryDirectory(dir=config.STATE_DIR) as tmp:
        staged = []
        for f in p.download:
            data = http.request(f.url, timeout=180)
            if _hash(data, f.hash_format) != f.hash:
                raise ValueError(f"download hash mismatch for {f.name} ({f.url})")
            tmp_path = Path(tmp) / posixpath.basename(f.path)
            tmp_path.write_bytes(data)
            staged.append((tmp_path, _safe_dest(server_dir, f.path)))
        for rel in p.remove:
            _safe_dest(server_dir, rel).unlink(missing_ok=True)
        for src, dest in staged:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), dest)
    save_managed({f.path for f in pack.server_files()})


def diff_mods(old, new):
    """Human-readable changes between two packs (all sides), for changelogs."""
    o = {f.name: f for f in old.files} if old else {}
    n = {f.name: f for f in new.files}
    lines = []
    for name in sorted(n.keys() - o.keys()):
        lines.append(f"+ {name} ({posixpath.basename(n[name].path)})")
    for name in sorted(o.keys() - n.keys()):
        lines.append(f"- {name}")
    for name in sorted(n.keys() & o.keys()):
        if n[name].path != o[name].path:
            lines.append(f"~ {name}: {posixpath.basename(o[name].path)} → {posixpath.basename(n[name].path)}")
    return lines
