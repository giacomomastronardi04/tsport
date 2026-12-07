"""Mette ogni nave lungo la banchina del suo terminal, dal lato dell'acqua e orientata come il molo.

Le coordinate sono in metri nel sistema di pipeline/geo/trieste.json (x verso est, y verso nord,
origine 45.65 N 13.77 E). Le banchine sono tratti presi dalla costa di OpenStreetMap.
Sinfomar non dà la posizione delle navi: la posizione è quella della banchina del terminal,
non quella reale (per quella serve l'AIS).
"""
import math
import os

from shapely import wkt
from shapely.geometry import Point, Polygon

from . import config as C

GEO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "geo")

# Tratti di banchina per luogo (x1, y1, x2, y2), nell'ordine in cui riempirli
BERTHS = {
    "Molo VII · TMT": [(-568, -1840, -1173, -2086), (-1019, -2458, -312, -2169)],
    "PLT · Scalo Legnami": [(291, -2287, 102, -2653), (635, -2092, 267, -2258)],
    "Molo VI · Samer": [(-969, -1501, -1597, -1602), (-1267, -1381, -1622, -1438)],
    "Molo VI · TIMT": [(-1267, -1381, -1622, -1438)],
    "Molo V": [(-1697, -966, -2031, -1020), (-2004, -1209, -1646, -1149)],
    "Terminal cereali": [(-1646, -1149, -2004, -1209)],
    "Punto Franco Nuovo": [(-1697, -966, -2031, -1020)],
    "Adriaterminal": [(-705, 1376, -583, 1069), (-583, 1069, -399, 1141)],
    # i due pontili SIOT in Baia di Muggia (San Sabba): petroliere sul lato esterno di ciascuno
    "SIOT · terminal petrolifero": [(410, -4375, 860, -4215, -1), (110, -4225, 560, -4040, 1)],
    "Canale navigabile": [(2528, -4573, 2365, -4652)],
}
# Navi in bacino di carenaggio all'Arsenale San Marco / Fincantieri: posizione e prua fisse
DOCKS = {"Porto industriale": [(-58, -1648, 89), (-20, -1600, 89), (130, -1660, 0)]}
ANCHORAGE = (-4300, -1700)        # rada, al largo delle dighe foranee
SIZE = {"Container": (260, 40), "Ro-Ro": (195, 27), "Cisterne": (250, 44), "Rinfuse e merci varie": (180, 30),
        "Rimorchiatore": (32, 12), "Altre": (70, 14)}
GAP = 25

_land = None


def land():
    global _land
    if _land is None:
        _land = wkt.loads(open(os.path.join(GEO, "land.wkt")).read())
    return _land


def kind(ship: dict) -> str:
    if "TUG" in ship["type"].upper():
        return "Rimorchiatore"
    if ship["cat"] == "Rinfuse e merci varie" and "GENERAL" in ship["type"].upper():
        return "Merci varie"
    return ship["cat"]


def size(k: str):
    return (120, 19) if k == "Merci varie" else SIZE.get(k, SIZE["Altre"])


def water_normal(x1, y1, x2, y2, side=0):
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    nx, ny = -dy / L, dx / L
    if side:                                     # lato imposto (pontili con acqua da entrambe le parti)
        return nx * side, ny * side
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    if land().contains(Point(mx + nx * 30, my + ny * 30)):
        nx, ny = -nx, -ny
    return nx, ny


def hull(s):
    a = math.radians(s["hdg"])
    ca, sa = math.cos(a), math.sin(a)
    l, b = s["L"] / 2, s["B"] / 2
    return Polygon([(s["x"] + ca * dx - sa * dy, s["y"] + sa * dx + ca * dy) for dx, dy in [(-l, -b), (l, -b), (l, b), (-l, b)]])


def overlap(s):
    h = hull(s)
    return h.intersection(land()).area / h.area


def place(ships: list[dict]):
    """Aggiunge a ogni nave x, y (m), hdg (gradi, 0 = est, antiorario), L, B, k (tipo di sagoma)."""
    by_place = {}
    for s in ships:
        by_place.setdefault(s["place"], []).append(s)
    for pl, group in by_place.items():
        if pl == "Rada":
            for i, s in enumerate(group):
                s["k"] = kind(s)
                s["L"], s["B"] = size(s["k"])
                s["x"], s["y"] = ANCHORAGE[0] + (i % 3) * 600 - 600, ANCHORAGE[1] + (i // 3) * 500 + (i % 2) * 250
                s["hdg"] = 25 + i * 17          # all'ancora le navi si orientano col vento
            continue
        if pl in DOCKS:
            for s in group:
                s["k"] = kind(s)
                s["L"], s["B"] = size(s["k"])
            group.sort(key=lambda s: s["L"])            # il bacino piccolo alla nave più piccola
            for s, (x, y, h) in zip(group, DOCKS[pl]):
                s["x"], s["y"], s["hdg"] = x, y, h
                s["L"], s["B"] = min(s["L"], 160), min(s["B"], 24)   # in bacino: misura massima del bacino
            continue
        segs = BERTHS.get(pl) or BERTHS["Punto Franco Nuovo"]
        cursor = [GAP] * len(segs)
        row = [0] * len(segs)
        for s in group:
            s["k"] = kind(s)
            s["L"], s["B"] = size(s["k"])
            for _ in range(len(segs) * 3):
                i = min(range(len(segs)), key=lambda j: (row[j], cursor[j]))
                x1, y1, x2, y2, *side = segs[i]
                seg_len = math.hypot(x2 - x1, y2 - y1)
                if cursor[i] + s["L"] + GAP > seg_len and cursor[i] > GAP:   # tratto pieno: seconda fila
                    row[i] += 1
                    cursor[i] = GAP
                    continue
                t = (cursor[i] + s["L"] / 2) / seg_len
                nx, ny = water_normal(x1, y1, x2, y2, side[0] if side else 0)
                off = s["B"] / 2 + 6 + row[i] * 50
                s["x"] = x1 + (x2 - x1) * t + nx * off
                s["y"] = y1 + (y2 - y1) * t + ny * off
                s["hdg"] = math.degrees(math.atan2(y2 - y1, x2 - x1))
                for _ in range(10):                      # se lo scafo tocca la banchina, scosta verso l'acqua
                    if overlap(s) < 0.01:
                        break
                    s["x"] += nx * 5
                    s["y"] += ny * 5
                cursor[i] += s["L"] + GAP
                break
    for s in ships:
        s["x"], s["y"], s["hdg"] = round(s["x"]), round(s["y"]), round(s["hdg"], 1)
    return ships


def to_m(lat, lon):
    kx = 111320 * math.cos(math.radians(45.65))
    return round((lon - 13.77) * kx), round((lat - 45.65) * 111132)


def trucks(total: int, red: int):
    """Camion fermi disposti in file sul piazzale dell'interporto di Fernetti (16,5 x 2,6 m ciascuno)."""
    path = os.path.join(GEO, "fernetti.wkt")
    if not total or not os.path.exists(path):
        return {"a": 0, "t": [], "c": None}
    yard = wkt.loads(open(path).read()).buffer(-12)
    rect = list(yard.minimum_rotated_rectangle.exterior.coords)
    edges = [(rect[i], rect[i + 1]) for i in range(4)]
    (ax, ay), (bx, by) = max(edges, key=lambda e: math.hypot(e[1][0] - e[0][0], e[1][1] - e[0][1]))
    ang = math.atan2(by - ay, bx - ax)
    ux, uy, vx, vy = math.cos(ang), math.sin(ang), -math.sin(ang), math.cos(ang)
    c = yard.centroid
    out = []
    # file di camion affiancati (passo 4,5 m), parcheggiati di traverso; tra una fila e l'altra 25 m di corsia
    for r in range(-12, 13):
        for col in range(-200, 201):
            x = c.x + ux * col * 4.5 + vx * r * 25
            y = c.y + uy * col * 4.5 + vy * r * 25
            if yard.buffer(-9).contains(Point(x, y)):
                out.append((abs(r), r, col, round(x), round(y)))
    out.sort()
    out = [(x, y) for *_, x, y in out][:total]
    return {"a": round(math.degrees(ang) + 90, 1), "c": [round(c.x), round(c.y)],
            "t": [[x, y, 1 if i < red else 0] for i, (x, y) in enumerate(out)]}
