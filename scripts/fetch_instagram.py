#!/usr/bin/env python3
"""Pull recent posts from other Instagram accounts through Meta's official Business Discovery API.

Needs two GitHub secrets: IG_TOKEN (a Page access token) and IG_USER_ID (your own
Instagram business account id). With either missing, this script quietly does nothing.
Output: data/instagram_raw.json, which fetch_feeds.py merges into the news list.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "instagram.json"
OUT = ROOT / "data" / "instagram_raw.json"
API = "https://graph.facebook.com/v21.0/"
LIMIT = 15


def call(user_id, token, handle):
    fields = ("business_discovery.username(%s){username,name,media.limit(%d)"
              "{id,caption,permalink,timestamp,media_type}}" % (handle, LIMIT))
    url = API + user_id + "?" + urllib.parse.urlencode({"fields": fields, "access_token": token})
    req = urllib.request.Request(url, headers={"User-Agent": "valleyofaz-reader/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def explain(exc):
    if isinstance(exc, urllib.error.HTTPError):
        try:
            err = json.loads(exc.read().decode("utf-8")).get("error", {})
        except Exception:  # noqa: BLE001
            return "HTTP %s" % exc.code
        code, msg = err.get("code"), (err.get("message") or "")[:110]
        if code == 190:
            return "Token expired or invalid. Make a new one and update IG_TOKEN."
        if code == 110 or "business" in msg.lower() or "not found" in msg.lower() or code == 100:
            return "Not a Business or Creator account, or the handle is wrong."
        return "Error %s: %s" % (code, msg)
    return (type(exc).__name__ + ": " + str(exc))[:140]


def main():
    token = os.environ.get("IG_TOKEN", "").strip()
    user_id = os.environ.get("IG_USER_ID", "").strip()
    accounts = [a for a in json.loads(CONFIG.read_text()).get("accounts", []) if a.get("handle")]
    if not token or not user_id or not accounts:
        print("Instagram: skipped (needs IG_TOKEN, IG_USER_ID and at least one account in instagram.json)")
        if OUT.exists():
            OUT.unlink()
        return 0
    posts, status = [], []
    for acct in accounts:
        handle = acct["handle"].lstrip("@").strip()
        st = {"handle": handle, "ok": False, "count": 0, "error": ""}
        try:
            data = call(user_id, token, handle)["business_discovery"]
            for m in (data.get("media") or {}).get("data", []):
                posts.append({
                    "handle": data.get("username") or handle,
                    "name": acct.get("name") or data.get("name") or handle,
                    "city": acct.get("city"),
                    "id": m.get("id"),
                    "caption": m.get("caption") or "",
                    "permalink": m.get("permalink") or "",
                    "timestamp": m.get("timestamp") or "",
                })
                st["count"] += 1
            st["ok"] = True
        except Exception as exc:  # noqa: BLE001
            st["error"] = explain(exc)
        status.append(st)
        print("Instagram @%s: %s" % (handle, "%d posts" % st["count"] if st["ok"] else st["error"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"generated": datetime.now(timezone.utc).isoformat(), "status": status, "posts": posts},
                              indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
