"""Discord webhook notifications. Silently skipped if DISCORD_WEBHOOK_URL isn't configured."""
import sys

from . import config, http


def post(content):
    url = config.get("DISCORD_WEBHOOK_URL")
    if not url:
        print(f"[discord disabled] {content}", file=sys.stderr)
        return
    if len(content) > 1990:
        content = content[:1950] + "\n… (truncated)"
    try:
        http.request(
            url,
            method="POST",
            data={"content": content, "username": "Boats 'N Hoes Bot", "allowed_mentions": {"parse": []}},
        )
    except Exception as e:  # notifications must never break the updater
        print(f"discord post failed: {e}", file=sys.stderr)
