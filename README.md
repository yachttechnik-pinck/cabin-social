# cabin-social

Postet freigegebene Beiträge automatisch auf Instagram (@cabin.denmark).

**Regel: Kein Beitrag geht ohne Freigabe online.** Ändert sich danach Bild, Text oder Termin, verfällt die Freigabe automatisch.

## Monatsablauf

1. Beiträge in Canva gestalten, Text und Termin im Redaktionsplan pflegen.
2. Claude exportiert die Folien als JPG (1080x1350) nach `docs/m/<id>/` und trägt den Beitrag in `schedule.json` ein.
3. `python3 tools/vorschau.py 2027-01` baut die Stapel-Vorschau. Claude zeigt sie zur Freigabe.
4. Der Stapel oder einzelne Beiträge werden freigegeben.
5. `python3 tools/freigeben.py --von CABIN --am 2026-12-28 <id>:<stand>` trägt die Freigabe ein, mit dem Stand aus der gezeigten Vorschau. Danach Push auf `main`.
6. GitHub postet zum Termin und schreibt die Media-ID in `posted.json`.

Nur freigegebene Beiträge pushen: Repo und Medien sind öffentlich.

## Dateien

| Datei | Inhalt |
|---|---|
| `schedule.json` | Zeitplan |
| `freigaben.json` | Freigaben mit Fingerabdruck der freigegebenen Fassung |
| `posted.json` | Gepostete Beiträge |
| `docs/m/` | Bilder und Videos, über GitHub Pages öffentlich |
| `config.json` | Konto, Zeitzone, höchste Verspätung (danach wird nicht nachgeholt) |

Eintrag in `schedule.json` (Termin in Berliner Zeit, `type`: image, carousel oder reel, bei reel optional `cover`):

```json
{"id": "c08-the-original", "titel": "The original", "termin": "2027-01-05T18:30", "type": "carousel",
 "media": ["m/c08-the-original/1.jpg", "m/c08-the-original/2.jpg"], "caption": "..."}
```

## Tests

`python3 tests/test_post.py`
