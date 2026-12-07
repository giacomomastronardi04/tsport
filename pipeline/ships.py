"""Navi dall'AIS (posizione reale) arricchite con Sinfomar (tipo, terminal, agenzia, rotta).

Coordinate in metri come pipeline/geo/trieste.json: x verso est, y verso nord, origine 45.65 N 13.77 E.
"""
import json
import math
import os
import re

from shapely import wkt
from shapely.geometry import Point

from . import berths
from . import config as C

GEO = berths.GEO
CATS = ["Container", "Cisterna", "Carico", "Passeggeri"]
_areas = None


def areas():
    global _areas
    if _areas is None:
        _areas = [(a["n"], wkt.loads(a["wkt"])) for a in json.load(open(os.path.join(GEO, "areas.json")))]
    return _areas


def norm(name: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (name or "").upper())


def category(ais_type, sinfomar_type: str = "") -> str:
    t = (sinfomar_type or "").upper()
    if "CONTAINER" in t:
        return "Container"
    if "TANKER" in t or (ais_type and 80 <= ais_type <= 89):
        return "Cisterna"
    if ais_type and 60 <= ais_type <= 69:
        return "Passeggeri"
    return "Carico"          # Ro-Ro, rinfuse, merci varie


def state(s) -> str:
    if s.get("status") == 1:
        return "ancora"
    if (s.get("sog") or 0) > 0.8 or s.get("status") == 0 and (s.get("sog") or 0) > 0.3:
        return "moto"
    return "ormeggio"


def heading(s, x, y) -> float:
    """Prua in gradi (0 = est, antiorario). Se l'AIS non la dà, allinea la nave alla banchina più vicina."""
    h = s.get("heading")
    if h is None or h >= 360:
        h = s.get("cog") if (s.get("sog") or 0) > 0.5 else None
    if h is not None:
        return round(90 - h, 1)
    edge = berths.land().boundary
    d = edge.project(Point(x, y))
    a, b = edge.interpolate(max(0, d - 30)), edge.interpolate(d + 30)
    return round(math.degrees(math.atan2(b.y - a.y, b.x - a.x)), 1)


def place(x, y, st) -> str:
    if st == "ancora":
        return "Rada di Trieste"
    best, dist = None, 400
    for n, poly in areas():
        dd = poly.distance(Point(x, y))
        if dd < dist:
            best, dist = n, dd
    if best == "SIOT":
        return "SIOT, pontili petroliferi"
    if best:
        return best
    if y < -3900 and x > 1500:
        return "Canale navigabile di Zaule"
    return "In navigazione" if st == "moto" else "Altrove nel porto"


def build(ais: dict, sinfomar_ships: list) -> list:
    sin = {norm(s["name"]): s for s in sinfomar_ships or []}
    (la0, la1), (lo0, lo1) = C.PORT_AREA["lat"], C.PORT_AREA["lon"]
    out = []
    for s in ais.get("ships", []):
        t = s.get("type") or 0
        if not (60 <= t <= 89) or (s.get("length") or 0) < C.AIS_MIN_LENGTH:
            continue
        if not (la0 <= s["lat"] <= la1 and lo0 <= s["lon"] <= lo1):
            continue
        x, y = berths.to_m(s["lat"], s["lon"])
        m = sin.get(norm(s["name"]), {})
        st = state(s)
        out.append({
            "n": s["name"] or str(s["mmsi"]), "mmsi": s["mmsi"], "x": x, "y": y, "h": heading(s, x, y),
            "L": s.get("length") or 150, "B": s.get("beam") or max(12, (s.get("length") or 150) / 6.5),
            "c": category(t, m.get("type", "")), "st": st, "p": place(x, y, st),
            "tsin": (m.get("type") or "").capitalize(), "term": m.get("terminal", ""), "ag": m.get("agent", ""),
            "fr": m.get("from", ""), "to": m.get("to", "") or s.get("destination", ""), "flag": s.get("flag") or "",
            "sog": s.get("sog"), "seen": s.get("seen") or "", "src": s.get("source", ""),
        })
    out.sort(key=lambda v: (v["p"], v["n"]))
    return out


# --- Navi in arrivo -------------------------------------------------------------------------
PORT = (45.645, 13.755)                       # imboccatura del porto, per le distanze
VIA = [(45.22, 13.33), (45.57, 13.56)]        # passaggio al largo dell'Istria per chi arriva da sud
TZ = 1                                        # ora italiana d'inverno (UTC+1); CEST non serve a dicembre


def _nm(a, b) -> float:
    la = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 60, (a[1] - b[1]) * 60 * math.cos(la))


def route(lat, lon) -> list:
    pts = [(lat, lon)]
    if lat < 45.3 and lon > 13.2:             # a sud dell'Istria: giro al largo di Salvore
        pts += VIA
    elif lat < 45.55 and lon > 13.25:
        pts += VIA[1:]
    return pts + [PORT]


def _eta_ais(s, now):
    import datetime as dt
    m = re.match(r"(\d\d)-(\d\d) (\d\d):(\d\d)", s or "")
    if not m:
        return None
    mo, d, h, mi = map(int, m.groups())
    if mo == 0 or d == 0:
        return None
    try:
        e = dt.datetime(now.year, mo, d, h, mi, tzinfo=dt.timezone.utc)
    except ValueError:
        return None
    if (now - e).days > 180:
        e = e.replace(year=now.year + 1)
    return e


def arrivals(ais: dict, now) -> list:
    """Navi mercantili fuori dall'area del porto con destinazione finale Trieste."""
    import datetime as dt
    from .sources import ais as A
    out = []
    for s in ais.get("ships", []):
        t = s.get("type") or 0
        if not (60 <= t <= 89) or (s.get("length") or 0) < C.AIS_MIN_LENGTH:
            continue
        if A.in_port(s["lat"], s["lon"]) or not A.to_trieste(s.get("destination")):
            continue
        pts = route(s["lat"], s["lon"])
        nm = sum(_nm(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        sog = s.get("sog") or 0
        ea = _eta_ais(s.get("eta"), now)
        if sog > 3:
            eta, how = now + dt.timedelta(hours=nm / sog), "stima"
        else:
            eta, how = ea, "dichiarata"
        if eta and eta < now - dt.timedelta(hours=6):
            eta, how = None, ""
        x, y = berths.to_m(s["lat"], s["lon"])
        loc = (eta + dt.timedelta(hours=TZ)) if eta else None
        out.append({
            "n": s["name"] or str(s["mmsi"]), "mmsi": s["mmsi"], "x": x, "y": y,
            "h": round(90 - (s.get("cog") if sog > 0.5 and s.get("cog") is not None else (s.get("heading") or 0)), 1),
            "L": s.get("length") or 150, "B": s.get("beam") or 25, "c": category(t), "sog": sog,
            "nm": round(nm), "eta": loc.strftime("%d/%m %H:%M") if loc else "n.d.", "how": how,
            "eta_ais": ((ea + dt.timedelta(hours=TZ)).strftime("%d/%m %H:%M") if ea else ""),
            "hrs": round((eta - now).total_seconds() / 3600, 1) if eta else None,
            "to": s.get("destination", ""), "flag": s.get("flag") or "", "src": s.get("source", ""),
            "st": "moto" if sog > 0.8 else "fermo",
            "route": [list(berths.to_m(a, b)) for a, b in pts],
        })
    out.sort(key=lambda v: (v["hrs"] is None, v["hrs"] or 0))
    return out
