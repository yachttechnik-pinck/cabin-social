#!/usr/bin/env python3
"""Baut die Stapel-Vorschau zum Freigeben: python3 tools/vorschau.py 2027-01  ->  vorschau.html"""
import base64
import html
import mimetypes
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import plan

TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
CSS = """
:root{color-scheme:light dark;--bg:light-dark(#f4f6fb,#121830);--karte:light-dark(#fff,#1b2447);--text:light-dark(#1f2a51,#eef2fc);
--leise:light-dark(#5a6385,#aeb9da);--linie:light-dark(#dde4f4,#32406f);--ok:light-dark(#1d6b46,#7fd6a8);--offen:light-dark(#8a4b00,#ffc27a)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 Poppins,system-ui,sans-serif}
main{max-width:860px;margin:auto;padding:32px 16px}h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:0}
.leise{color:var(--leise)}article{background:var(--karte);border:1px solid var(--linie);border-radius:10px;padding:20px;margin-top:20px}
.medien{display:flex;gap:10px;overflow-x:auto;margin:14px 0}.medien img,.medien video{height:340px;border-radius:6px;flex:none}
.caption{white-space:pre-wrap;max-width:65ch;overflow-wrap:anywhere}.ok{color:var(--ok);font-weight:600}.offen{color:var(--offen);font-weight:600}
"""


def medium(m):
    typ = mimetypes.guess_type(m)[0]
    with open(plan.pfad("docs", m), "rb") as f:
        src = f"data:{typ};base64," + base64.b64encode(f.read()).decode()
    return f'<video controls src="{src}"></video>' if typ == "video/mp4" else f'<img alt="{html.escape(m)}" src="{src}">'


def karte(p, freigaben, posted):
    t, fehl = plan.termin(p), plan.fehler(p)
    if p["id"] in posted:
        status = '<span class="ok">Gepostet</span>'
    elif fehl:
        status = f'<span class="offen">Unvollständig: {html.escape("; ".join(fehl))}</span>'
    elif plan.freigegeben(p, freigaben):
        status = '<span class="ok">Freigegeben</span>'
    else:
        status = '<span class="offen">Wartet auf Freigabe</span>'
    da = [m for m in p["media"] if os.path.isfile(plan.pfad("docs", m))]
    stand = "" if fehl else f" · Stand {plan.fingerabdruck(p)[:8]}"
    return (f'<article><h2>{html.escape(p["titel"])}</h2>'
            f'<div class="leise">{TAGE[t.weekday()]} {t:%d.%m.%Y, %H:%M} Uhr · {html.escape(p["id"])}{stand}</div>{status}'
            f'<div class="medien">{"".join(map(medium, da))}</div><div class="caption">{html.escape(p["caption"])}</div></article>')


monat = sys.argv[1]
posts = sorted((p for p in plan.laden("schedule.json") if p["termin"].startswith(monat)), key=plan.termin)
freigaben, posted = plan.laden("freigaben.json"), plan.laden("posted.json")
seite = (f'<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>Freigabe Cabin {monat}</title><meta name="claude:search" content="Stapel-Vorschau geplanter Instagram-Beiträge '
         f'mit Bildern, Text, Termin und Freigabestatus. Zum Durchsehen und Freigeben vor dem Posten.">'
         f'<style>{CSS}</style></head><body><main><h1>Freigabe {monat[5:]}/{monat[:4]}</h1>'
         f'<p class="leise">{len(posts)} {"Beitrag" if len(posts) == 1 else "Beiträge"} für @{plan.laden("config.json")["instagram"]}. Ohne Freigabe geht keiner online.</p>'
         + "".join(karte(p, freigaben, posted) for p in posts) + "</main></body></html>")
with open(plan.pfad("vorschau.html"), "w", encoding="utf-8") as f:
    f.write(seite)
print(f"{len(posts)} Beiträge in vorschau.html")
