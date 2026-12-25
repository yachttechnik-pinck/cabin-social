"""Gemeinsame Funktionen: Zeitplan laden, Beitrag prüfen, Fingerabdruck für die Freigabe."""
import hashlib
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.environ.get("PLAN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TYPEN = ("image", "carousel", "reel")


def pfad(*teile):
    return os.path.join(ROOT, *teile)


def laden(name):
    with open(pfad(name), encoding="utf-8") as f:
        return json.load(f)


def speichern(name, daten):
    with open(pfad(name), "w", encoding="utf-8") as f:
        json.dump(daten, f, indent=2, ensure_ascii=False)
        f.write("\n")


def termin(post):
    """Termine stehen als Berliner Ortszeit im Plan, z. B. 2027-01-05T18:30."""
    return datetime.fromisoformat(post["termin"]).replace(tzinfo=ZoneInfo(laden("config.json")["zeitzone"]))


def dateien(post):
    return post["media"] + ([post["cover"]] if post.get("cover") else [])


def fingerabdruck(post):
    """Ändert sich, sobald Bild, Reihenfolge, Text, Typ oder Termin geändert wird."""
    h = hashlib.sha256()
    kopf = {k: post.get(k) for k in ("id", "termin", "type", "caption", "media", "cover")}
    h.update(json.dumps(kopf, sort_keys=True, ensure_ascii=False).encode())
    for m in dateien(post):
        with open(pfad("docs", m), "rb") as f:
            h.update(hashlib.sha256(f.read()).digest())
    return h.hexdigest()


def fehler(post):
    """Verstöße gegen die Instagram-Vorgaben, leer = in Ordnung."""
    f = []
    n = len(post["media"])
    if post["type"] not in TYPEN:
        f.append(f"unbekannter Typ {post['type']}")
    if post["type"] == "carousel" and not 2 <= n <= 10:
        f.append(f"Karussell braucht 2 bis 10 Folien, hat {n}")
    if post["type"] in ("image", "reel") and n != 1:
        f.append(f"{post['type']} braucht genau eine Datei, hat {n}")
    endung = ".mp4" if post["type"] == "reel" else (".jpg", ".jpeg")
    f += [f"falsches Dateiformat: {m}" for m in post["media"] if not m.lower().endswith(endung)]
    f += [f"Datei fehlt: {m}" for m in dateien(post) if not os.path.isfile(pfad("docs", m))]
    if not post["caption"].strip():
        f.append("Caption fehlt")
    if len(post["caption"]) > 2200:
        f.append("Caption länger als 2200 Zeichen")
    if post["caption"].count("#") > 30:
        f.append("mehr als 30 Hashtags")
    return f


def freigegeben(post, freigaben):
    eintrag = freigaben.get(post["id"])
    return bool(eintrag) and not fehler(post) and eintrag["fingerabdruck"] == fingerabdruck(post)
