"""Prüft 116117-termine.de auf neue Termine und schickt eine ntfy-Push-Nachricht."""
import json
import os
import pathlib
import sys

import requests

URL = "https://www.116117-termine.de/wp2/web/api/umkreissuche/durchfuehren"
PARAMS = {"plz": "01129", "leistungsmerkmale": "W981"}
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Referer": "https://www.116117-termine.de/",
}
STATE = pathlib.Path("state.json")
SITE = "https://www.116117-termine.de/"


def fetch():
    r = requests.get(URL, params=PARAMS, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()


def extract_slots(data):
    """Gibt {slotId: Beschreibung} für alle verfügbaren Termine zurück."""
    out = {}
    for e in data.get("suchergebnisse", []):
        for key in ("praesenztermin", "videosprechstundentermin"):
            for s in e.get(key) or []:
                if not s.get("verfuegbar", True) or "slotId" not in s:
                    continue
                art = "Video" if key.startswith("video") else "vor Ort"
                out[s["slotId"]] = (
                    f"{e.get('wochentag', '')} {e.get('datum', '?')} {s.get('terminzeit', '')} ({art})\n"
                    f"{e.get('einrichtungsname', '?')}, {e.get('ort', '')}"
                    f" ({e.get('distanz', '?')} km)\n"
                    f"Tel: {e.get('telefonnummer', '-')}"
                )
    return out


def notify(title, message, topic):
    requests.post(
        "https://ntfy.sh/",
        json={
            "topic": topic,
            "title": title,
            "message": message,
            "click": SITE,
            "priority": 4,
        },
        timeout=30,
    ).raise_for_status()


def main():
    topic = os.environ["NTFY_TOPIC"]
    current = extract_slots(fetch())

    if STATE.exists():
        old = set(json.loads(STATE.read_text()))
        new_ids = [i for i in current if i not in old]
        if new_ids:
            msg = "\n\n".join(current[i] for i in new_ids[:5])
            if len(new_ids) > 5:
                msg += f"\n\n... und {len(new_ids) - 5} weitere"
            notify(f"{len(new_ids)} neue(r) Termin(e)!", msg, topic)
            print("Benachrichtigung gesendet:", new_ids)
        else:
            print("Nichts Neues.")
    else:
        notify(
            "Termin-Überwachung läuft",
            f"Erster Lauf erfolgreich. Aktuell {len(current)} Termin(e) bekannt.",
            topic,
        )
        print("Erster Lauf, Stand gespeichert.")

    STATE.write_text(json.dumps(sorted(current)))


if __name__ == "__main__":
    try:
        main()
    except requests.HTTPError as exc:
        print("HTTP-Fehler:", exc, file=sys.stderr)
        sys.exit(1)
