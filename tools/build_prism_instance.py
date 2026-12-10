#!/usr/bin/env python3
"""Build a Prism Launcher instance zip that syncs the pack on every launch.

Usage: build_prism_instance.py <packwiz-installer-bootstrap.jar> <out.zip>
"""
import json
import sys
import tomllib
import zipfile
from pathlib import Path

PACK_URL = "https://raw.githubusercontent.com/maxmason0322/boats-n-hoes/main/pack/pack.toml"
NAME = "Boats 'N Hoes"


def main(bootstrap, out):
    pack = tomllib.loads(Path("pack/pack.toml").read_text())
    mc, loader = pack["versions"]["minecraft"], pack["versions"]["fabric"]
    mmc_pack = {
        "formatVersion": 1,
        "components": [
            {"uid": "net.minecraft", "version": mc, "important": True},
            {"uid": "net.fabricmc.fabric-loader", "version": loader},
        ],
    }
    instance_cfg = "\n".join([
        "[General]",
        "ConfigVersion=1.2",
        "InstanceType=OneSix",
        f"name={NAME}",
        "iconKey=default",
        "OverrideCommands=true",
        f'PreLaunchCommand="$INST_JAVA" -jar packwiz-installer-bootstrap.jar {PACK_URL}',
        "",
    ])
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("instance.cfg", instance_cfg)
        z.writestr("mmc-pack.json", json.dumps(mmc_pack, indent=2))
        z.write(bootstrap, ".minecraft/packwiz-installer-bootstrap.jar")
        z.writestr(".minecraft/mods/.keep", "")
    print(f"built {out} for Minecraft {mc} + Fabric {loader}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
