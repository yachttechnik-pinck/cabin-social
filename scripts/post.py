#!/usr/bin/env python3
"""Postet den fälligen, freigegebenen Beitrag auf Instagram (Graph API, System-User-Token).

Ohne gültige Freigabe in freigaben.json geht nichts online, auch nicht beim manuellen Start.

Umgebung:
  IG_ACCESS_TOKEN  Token (Pflicht, außer bei DRY_RUN)
  IG_USER_ID       Instagram-Konto-ID
  MEDIA_BASE_URL   öffentliche Basis-URL der Medien
  DRY_RUN=1        nur prüfen, nichts posten
  POST_ID=<id>     genau diesen Beitrag jetzt posten
Nur Python-Standardbibliothek.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import plan

API = os.environ.get("IG_API_BASE", "https://graph.facebook.com") + "/" + os.environ.get("IG_API_VERSION", "v22.0")
TOKEN = os.environ.get("IG_ACCESS_TOKEN", "")
BASE = os.environ.get("MEDIA_BASE_URL", "").rstrip("/")
DRY = os.environ.get("DRY_RUN") == "1"
# GitHub startet geplante Läufe oft zu spät. Ein Beitrag, der in den nächsten 55 Min. fällig ist, wird abgewartet.
EARLY = timedelta(minutes=55)
PAUSE = float(os.environ.get("POLL_SECONDS", "10"))


def log(*a):
    print(*a, flush=True)


def call(method, path, **params):
    data = urllib.parse.urlencode({**params, "access_token": TOKEN}).encode()
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"API-Fehler {e.code} bei {method} {path}: {e.read().decode(errors='replace')}")


def reachable(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
            return r.status == 200
    except Exception:
        return False


def wait_ready(container_id, timeout_s=600):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        st = call("GET", container_id, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Container {container_id} meldet {st}")
        time.sleep(PAUSE)
    raise SystemExit(f"Container {container_id} nach {timeout_s} s nicht fertig")


def konto():
    """Prüft, dass Token und ID wirklich zum Cabin-Konto gehören, nicht zu einer anderen Marke."""
    uid = os.environ.get("IG_USER_ID", "").strip()
    if not TOKEN or not uid:
        raise SystemExit("IG_ACCESS_TOKEN oder IG_USER_ID fehlt")
    name = call("GET", uid, fields="username").get("username")
    soll = plan.laden("config.json")["instagram"]
    if name != soll:
        raise SystemExit(f"Falsches Konto: Token gehört zu @{name}, erwartet ist @{soll}. Nichts gepostet.")
    log(f"Konto: @{name}")
    return uid


def schon_online(uid, post):
    """Findet denselben Text unter den letzten Beiträgen, falls posted.json nicht gespeichert wurde."""
    for m in call("GET", f"{uid}/media", fields="id,caption", limit=25).get("data", []):
        if (m.get("caption") or "").strip() == post["caption"].strip():
            return m["id"]
    return None


def publish(uid, post):
    urls = [f"{BASE}/{m}" for m in post["media"]]
    caption = post["caption"]
    if post["type"] == "image":
        c = call("POST", f"{uid}/media", image_url=urls[0], caption=caption)["id"]
    elif post["type"] == "carousel":
        kids = []
        for u in urls:
            kid = call("POST", f"{uid}/media", image_url=u, is_carousel_item="true")["id"]
            wait_ready(kid)
            kids.append(kid)
        c = call("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(kids), caption=caption)["id"]
    else:
        params = dict(media_type="REELS", video_url=urls[0], caption=caption, share_to_feed="true")
        if post.get("cover"):
            params["cover_url"] = f"{BASE}/{post['cover']}"
        c = call("POST", f"{uid}/media", **params)["id"]
    wait_ready(c)
    return call("POST", f"{uid}/media_publish", creation_id=c)["id"]


def auswahl(schedule, freigaben, posted, now, only=None):
    """Liefert den nächsten Beitrag, der gepostet werden darf, oder None."""
    if only and only not in {p["id"] for p in schedule}:
        raise SystemExit(f"Beitrag {only} nicht in schedule.json")
    spaet = timedelta(hours=plan.laden("config.json")["max_verspaetung_stunden"])
    for p in sorted(schedule, key=plan.termin):
        if p["id"] in posted or (only and p["id"] != only):
            continue
        if not only and plan.termin(p) > now + EARLY:
            continue
        if not plan.freigegeben(p, freigaben):
            log(f"GESPERRT: {p['id']} ({p['termin']}) hat keine gültige Freigabe")
            continue
        if not only and plan.termin(p) < now - spaet:
            log(f"ÜBERFÄLLIG: {p['id']} ({p['termin']}) wird nicht automatisch nachgeholt")
            continue
        return p
    return None


def main():
    post = auswahl(plan.laden("schedule.json"), plan.laden("freigaben.json"), plan.laden("posted.json"),
                   datetime.now(timezone.utc), os.environ.get("POST_ID"))
    if DRY and TOKEN:
        konto()
    if not post:
        log("Nichts zu posten.")
        return
    log(f"Fällig: {post['id']} ({post['type']}, {post['termin']})")
    missing = [m for m in plan.dateien(post) if not reachable(f"{BASE}/{m}")]
    if missing:
        sys.exit(f"Medien nicht erreichbar, nächster Lauf versucht es erneut: {missing}")
    if DRY:
        log("DRY_RUN: würde posten mit Caption:\n" + post["caption"])
        return

    uid = konto()
    wait = (plan.termin(post) - datetime.now(timezone.utc)).total_seconds()
    if not os.environ.get("POST_ID") and wait > 0:
        log(f"Warte {int(wait // 60)} Min. bis zum Termin")
        time.sleep(wait)
    media_id = schon_online(uid, post)
    if media_id:
        log("Beitrag ist schon online, wird nur vermerkt.")
    else:
        media_id = publish(uid, post)
    posted = plan.laden("posted.json")
    posted[post["id"]] = {"media_id": media_id,
                          "posted_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    plan.speichern("posted.json", posted)
    log(f"Gepostet: {post['id']}, Media-ID {media_id}")


if __name__ == "__main__":
    main()
