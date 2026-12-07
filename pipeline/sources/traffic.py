"""Traffico sulle strade dei camion tra Fernetti e il porto, da TomTom Traffic Flow (Segment Data).

Ogni ora legge velocità attuale e velocità a traffico libero nei punti di pipeline/geo/routes.json (circa 30
richieste, dentro la quota gratuita). Serve la chiave TOMTOM_KEY nei Secrets del repository GitHub.
Senza chiave la funzione restituisce un elenco vuoto e la pagina lo dice.
"""
import json
import os

import requests

from .. import berths

URL = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/12/json"
ROUTES = os.path.join(berths.GEO, "routes.json")


def collect() -> dict:
    key = os.environ.get("TOMTOM_KEY", "").strip()
    if not key:
        return {"segments": [], "note": "Chiave TomTom non configurata"}
    seen, segs, errors = set(), [], 0
    for p in json.load(open(ROUTES))["points"]:
        try:
            r = requests.get(URL, params={"point": f"{p['lat']},{p['lon']}", "unit": "KMPH", "key": key}, timeout=20)
            r.raise_for_status()
            f = r.json()["flowSegmentData"]
        except Exception:
            errors += 1
            continue
        pts = [berths.to_m(c["latitude"], c["longitude"]) for c in f.get("coordinates", {}).get("coordinate", [])]
        sig = (pts[0], pts[-1]) if pts else None
        if not pts or sig in seen:
            continue
        seen.add(sig)
        cur, ff = f.get("currentSpeed") or 0, f.get("freeFlowSpeed") or 0
        segs.append({"pts": [list(q) for q in pts], "cur": cur, "ff": ff, "r": round(cur / ff, 2) if ff else None,
                     "closed": bool(f.get("roadClosure")), "conf": f.get("confidence")})
    return {"segments": segs, "errors": errors, "attribution": "Traffico © TomTom"}
