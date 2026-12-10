#!/usr/bin/env python3
"""Bring the packwiz pack up to date. Run from the repo root with `packwiz` on PATH.

1. If Mojang has a newer Minecraft release AND Fabric + every mod in the pack has a build
   for it, migrate the pack to that version.
2. Move to the latest stable Fabric loader.
3. Update every mod to its newest compatible version.
4. Keep each mod's `side` (client/server/both) exactly as we set it.

Writes a changelog to $CHANGELOG (or stdout). Exit code 0 either way; the caller checks git status.
"""
import json
import os
import re
import subprocess
import sys
import tomllib
import urllib.parse
import urllib.request
from pathlib import Path

PACK = Path("pack")
UA = {"User-Agent": "boats-n-hoes-automation/1.0 (+https://github.com/maxmason0322/boats-n-hoes)"}


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


def packwiz(*args):
    print("+ packwiz", *args, flush=True)
    subprocess.run(["packwiz", *args, "-y"], cwd=PACK, check=True)


def read_mods():
    mods = {}
    for f in sorted((PACK / "mods").glob("*.pw.toml")):
        mods[f.name] = tomllib.loads(f.read_text())
    return mods


def mod_supports(mod, mc):
    mr = mod.get("update", {}).get("modrinth")
    if not mr:
        return False, "not a Modrinth mod"
    q = urllib.parse.urlencode({"loaders": json.dumps(["fabric"]), "game_versions": json.dumps([mc])})
    versions = get_json(f"https://api.modrinth.com/v2/project/{mr['mod-id']}/version?{q}")
    return bool(versions), "" if versions else "no build yet"


def main():
    pack = tomllib.loads((PACK / "pack.toml").read_text())
    mc = pack["versions"]["minecraft"]
    before = read_mods()
    notes = []

    latest = get_json("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")["latest"]["release"]
    if vtuple(latest) > vtuple(mc):
        blockers = []
        if not get_json(f"https://meta.fabricmc.net/v2/versions/loader/{latest}"):
            blockers.append("Fabric loader")
        for mod in before.values():
            ok, why = mod_supports(mod, latest)
            if not ok:
                blockers.append(f"{mod['name']} ({why})")
        if blockers:
            print(f"Minecraft {latest} is out, still waiting on: {', '.join(blockers)}")
        else:
            print(f"Everything supports Minecraft {latest}; migrating")
            packwiz("migrate", "minecraft", latest)
            notes.append(f"Minecraft {mc} → {latest}")

    loader_before = tomllib.loads((PACK / "pack.toml").read_text())["versions"].get("fabric")
    packwiz("migrate", "loader", "latest")
    packwiz("update", "--all")

    # Restore our side settings if an update rewrote them (e.g. AMCDB must stay server-only).
    for name, mod in before.items():
        path = PACK / "mods" / name
        if path.exists():
            text = path.read_text()
            fixed = re.sub(r'^side = ".*"$', f'side = "{mod.get("side", "both")}"', text, count=1, flags=re.M)
            if fixed != text:
                path.write_text(fixed)
    packwiz("refresh")

    after_pack = tomllib.loads((PACK / "pack.toml").read_text())
    loader_after = after_pack["versions"].get("fabric")
    if loader_after != loader_before:
        notes.append(f"Fabric loader {loader_before} → {loader_after}")
    after = read_mods()
    for name in sorted(before.keys() | after.keys()):
        b, a = before.get(name), after.get(name)
        if b and a and b["filename"] != a["filename"]:
            notes.append(f"{a['name']}: {b['filename']} → {a['filename']}")

    text = "\n".join(notes)
    out = os.environ.get("CHANGELOG")
    if out:
        Path(out).write_text(text)
    print(text or "no updates")


if __name__ == "__main__":
    sys.exit(main())
