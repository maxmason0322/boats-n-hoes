"""Minecraft RCON client. Reads port/password from server.properties."""
import json
import socket
import struct

from . import config


def load_props():
    props = {}
    with open(config.SERVER_DIR / "server.properties", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                props[k] = v
    return props


def _packet(req_id, ptype, body):
    payload = struct.pack("<ii", req_id, ptype) + body.encode("utf-8") + b"\x00\x00"
    return struct.pack("<i", len(payload)) + payload


def _recv(sock):
    def read_n(n):
        buf = b""
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("RCON connection closed")
            buf += chunk
        return buf

    (length,) = struct.unpack("<i", read_n(4))
    data = read_n(length)
    req_id, ptype = struct.unpack("<ii", data[:8])
    return req_id, ptype, data[8:-2].decode("utf-8", "replace")


def command(cmd, timeout=10.0):
    props = load_props()
    if props.get("enable-rcon") != "true" or not props.get("rcon.password"):
        raise RuntimeError("RCON is not enabled in server.properties")
    port = int(props.get("rcon.port", "25575"))
    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as s:
        s.sendall(_packet(1, 3, props["rcon.password"]))
        req_id, _, _ = _recv(s)
        if req_id == -1:
            raise PermissionError("RCON authentication failed")
        s.sendall(_packet(2, 2, cmd))
        _, _, body = _recv(s)
        return body


def online_players():
    """Return the list of online player names, or None if the server isn't reachable."""
    try:
        out = command("list")
    except Exception:
        return None
    # "There are 2 of a max of 7 players online: alice, bob"
    names = out.split(":", 1)[1].strip() if ":" in out else ""
    return [n.strip() for n in names.split(",") if n.strip()]


def tellraw(target, parts):
    """Send a formatted message. parts: list of (text, color) tuples."""
    comps = [{"text": "[Tasks] ", "color": "gold"}] + [{"text": t, "color": c} for t, c in parts]
    out = command(f"tellraw {target} {json.dumps(comps, ensure_ascii=False)}")
    if "<--[HERE]" in out:
        raise ValueError(f"tellraw rejected: {out}")


def say(msg):
    command("say " + msg.replace("\n", " "))
