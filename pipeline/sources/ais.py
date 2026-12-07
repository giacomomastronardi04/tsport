"""Posizioni AIS delle navi nel Golfo di Trieste, da Open Waters AIS (https://openwaters.io/ais/).

Endpoint REST anonimo, senza chiave: GET https://ais.openwaters.io/v1/vessels?bbox=minLat,minLon,maxLat,maxLon
Restituisce le navi sentite negli ultimi 30 minuti (e quelle ferme sentite fino a 7 giorni fa).

Attenzione alle condizioni d'uso: ogni posizione porta la sua fonte (aisstream, aishub, stazioni volontarie).
AISHub vieta di passare a terzi le posizioni: per questo le fonti pubblicate si scelgono in config.AIS_SOURCES.
aisstream.io chiude il 31/12/2026: da allora Open Waters userà solo stazioni volontarie e partner.
"""
import re

import requests

from .. import config as C

URL = "https://ais.openwaters.io/v1/vessels"
HEADERS = {"User-Agent": "TSPort/1.0 (progetto universitario, aggiornamento orario)"}


def _source(src: str) -> str:
    return "station" if (src or "").startswith("station") else (src or "")


TILES = [(la, lo) for la in (39.8, 41.3, 42.8, 44.3) for lo in (12, 14, 16, 18)]   # Adriatico, 1.5° x 2°


def _row(q, lon, lat) -> dict:
    return {"name": (q.get("name") or "").strip(), "mmsi": q.get("mmsi"), "type": q.get("type"),
            "length": q.get("length"), "beam": q.get("beam"), "heading": q.get("heading"),
            "cog": q.get("cog"), "sog": q.get("sog"), "status": q.get("nav_status"),
            "destination": (q.get("destination") or "").strip(), "eta": q.get("eta") or "",
            "source": _source(q.get("source")), "lat": lat, "lon": lon, "seen": q.get("seen"), "flag": q.get("flag")}


def collect(sources=None) -> dict:
    """Interroga l'Adriatico a riquadri (risposte troncate oltre una certa dimensione).
    Tiene le navi nell'area del porto e quelle con destinazione finale Trieste (navi in arrivo)."""
    sources = sources or C.AIS_SOURCES
    seen, ships, skipped, attr, errors = set(), [], 0, {}, 0
    for la, lo in TILES:
        try:
            r = requests.get(URL, params={"bbox": f"{la},{lo},{la + 1.5},{lo + 2}"}, headers=HEADERS, timeout=40)
            r.raise_for_status()
            data = r.json()
        except Exception:
            errors += 1
            continue
        attr.update(data.get("attribution") or {})
        for f in data.get("features", []):
            q = f.get("properties", {})
            if q.get("mmsi") in seen:
                continue
            seen.add(q.get("mmsi"))
            lon, lat = f["geometry"]["coordinates"]
            row = _row(q, lon, lat)
            if not (in_port(lat, lon) or to_trieste(row["destination"])):
                continue
            if row["source"] not in sources:
                skipped += 1
                continue
            ships.append(row)
    if errors == len(TILES):
        return {"ships": [], "note": "Open Waters AIS non raggiungibile", "attribution": ""}
    import datetime as dt
    return {"ships": ships, "skipped_sources": skipped, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
            "attribution": "; ".join(sorted(set(attr.get(k, "") for k in sources) - {""})) or "Open Waters AIS",
            "note": "Open Waters AIS, fotografia oraria dell'Adriatico"}


def in_port(lat, lon) -> bool:
    (a, b), (c, d) = C.PORT_AREA["lat"], C.PORT_AREA["lon"]
    return a <= lat <= b and c <= lon <= d


def to_trieste(dest: str) -> bool:
    """Destinazione finale (dopo l'ultimo '>') Trieste: ITTRS, TRIESTE, TRIEST."""
    last = re.split(r">|=>|->", (dest or "").upper())[-1]
    return bool(re.search(r"TRS|TRIESTE|TRIEST", re.sub(r"[^A-Z]", "", last)))


def from_snapshot(path: str, sources=None) -> dict:
    """Legge una fotografia salvata (data/ais_snapshot.txt), per la pagina di prova."""
    sources = sources or C.AIS_SOURCES
    keys = ["name", "mmsi", "type", "length", "beam", "heading", "cog", "sog", "status", "destination", "eta",
            "source", "lat", "lon", "seen", "flag"]
    ships = []
    for line in open(path):
        if line.startswith("#") or not line.strip():
            continue
        row = dict(zip(keys, line.rstrip("\n").split("|")))
        for k in ("mmsi", "type", "length", "beam", "status"):
            row[k] = int(row[k]) if row[k] not in ("", None) else None
        for k in ("heading", "cog", "sog", "lat", "lon"):
            row[k] = float(row[k]) if row[k] not in ("", None) else None
        if row["source"] in sources:
            ships.append(row)
    return {"ships": ships, "note": "Fotografia Open Waters AIS", "attribution": "Open Waters AIS"}
