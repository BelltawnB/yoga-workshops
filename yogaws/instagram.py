"""Optional: read recent public posts from studios' Instagram *professional* accounts
via Meta's official Business Discovery API. Off unless IG_USER_ID and IG_ACCESS_TOKEN
are set. Personal (non-business) Instagram accounts can't be read this way."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import requests

GRAPH = "https://graph.facebook.com/v23.0"


def enabled() -> bool:
    return bool(os.getenv("IG_USER_ID") and os.getenv("IG_ACCESS_TOKEN"))


def recent_captions(handle: str, days: int = 60, limit: int = 25) -> str:
    """Return recent post captions as text, or '' if unavailable."""
    if not enabled() or not handle:
        return ""
    handle = handle.lstrip("@").strip()
    fields = (f"business_discovery.username({handle})"
              f"{{media.limit({limit}){{caption,timestamp,permalink}}}}")
    try:
        r = requests.get(f"{GRAPH}/{os.environ['IG_USER_ID']}",
                         params={"fields": fields, "access_token": os.environ["IG_ACCESS_TOKEN"]},
                         timeout=30)
        if r.status_code != 200:
            print(f"  instagram @{handle}: {r.status_code} {r.text[:120]}")
            return ""
        media = r.json().get("business_discovery", {}).get("media", {}).get("data", [])
    except Exception as e:
        print(f"  instagram @{handle}: {e}")
        return ""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    parts = []
    for m in media:
        try:
            ts = datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
        except Exception:
            continue
        if ts >= cutoff and m.get("caption"):
            parts.append(f"[Instagram post {ts.date()} — {m.get('permalink','')}]\n{m['caption']}")
    return "\n\n".join(parts)
