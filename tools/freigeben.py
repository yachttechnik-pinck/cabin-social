#!/usr/bin/env python3
"""Trägt Freigaben ein: python3 tools/freigeben.py --von CABIN --am 2026-12-28 c08-the-original:1a2b3c4d [weitere]

Nur ausführen, wenn genau diese Beiträge in der gezeigten Fassung freigegeben wurden.
Der Stand steht in der Vorschau an jedem Beitrag, damit nur die gezeigte Fassung gilt.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import plan

a = argparse.ArgumentParser()
a.add_argument("--von", required=True)
a.add_argument("--am", required=True, help="Datum der Freigabe, JJJJ-MM-TT")
a.add_argument("beitraege", nargs="+", metavar="ID:STAND", help="ID und Stand aus der Vorschau, z. B. c08-the-original:1a2b3c4d")
args = a.parse_args()

posts = {p["id"]: p for p in plan.laden("schedule.json")}
freigaben = plan.laden("freigaben.json")
for angabe in args.beitraege:
    pid, _, stand = angabe.partition(":")
    if pid not in posts:
        sys.exit(f"{pid} steht nicht in schedule.json")
    if plan.fehler(posts[pid]):
        sys.exit(f"{pid}: " + "; ".join(plan.fehler(posts[pid])))
    fp = plan.fingerabdruck(posts[pid])
    if len(stand) < 8 or not fp.startswith(stand):
        sys.exit(f"{pid}: Stand {stand or '(fehlt)'} passt nicht zur aktuellen Fassung {fp[:8]}. Neu zeigen und freigeben lassen.")
    freigaben[pid] = {"von": args.von, "am": args.am, "fingerabdruck": fp}
plan.speichern("freigaben.json", freigaben)
print("Freigegeben: " + ", ".join(args.beitraege))
