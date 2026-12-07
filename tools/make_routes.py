"""Percorsi dei camion da Fernetti ai terminal, calcolati sulla rete stradale OSM della carta (strade principali),
e punti in cui leggere il traffico (TomTom) lungo quei percorsi. Scrive pipeline/geo/routes.json."""
import json
import math
import os

import networkx as nx
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = json.load(open(os.path.join(ROOT, "docs", "geo.json")))
KX, KY, LAT0, LON0 = 111320 * math.cos(math.radians(45.65)), 111132, 45.65, 13.77

# ingressi dei camion: varchi dei terminal, dove la strada pubblica entra nel porto
GATES = {
    "PLT": (560, -2330), "Molo VII": (-430, -2050), "Molo VI": (-1000, -1320), "Molo V": (-1500, -980),
    "Scalo Legnami": (700, -1850), "SIOT": (1100, -4000), "Adriaterminal": (-300, 1300), "FREEeste": (6300, -4250),
}
FERNETTI = (4232, 5422)


def dec(a):
    x, y = a[0], a[1]
    out = [(x, y)]
    for i in range(2, len(a), 2):
        x += a[i]; y += a[i + 1]; out.append((x, y))
    return out


def main():
    lines = []
    for key, w in (("h1", 0.6), ("h2", 1.0), ("h3", 1.6)):
        for a in G["layers"][key]:
            p = dec(a)
            if len(p) > 1:
                lines.append((LineString(p), w))
    # nodi agli incroci: unione delle linee per tipo, poi grafo con peso = lunghezza x preferenza
    g = nx.Graph()
    for key, w in (("h1", 0.6), ("h2", 1.0), ("h3", 1.6)):
        merged = unary_union([l for l, ww in lines if ww == w])
        for seg in getattr(merged, "geoms", [merged]):
            c = [(round(x), round(y)) for x, y in seg.coords]
            for a, b in zip(c, c[1:]):
                d = math.dist(a, b)
                if d and (not g.has_edge(a, b) or g[a][b]["w"] > d * w):
                    g.add_edge(a, b, w=d * w, d=d)
    # collega nodi vicini (< 12 m): incroci persi con la semplificazione delle linee
    nodes = list(g.nodes)
    grid = {}
    for n in nodes:
        grid.setdefault((n[0] // 12, n[1] // 12), []).append(n)
    for n in nodes:
        gx, gy = n[0] // 12, n[1] // 12
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for m in grid.get((gx + dx, gy + dy), []):
                    if m != n and math.dist(m, n) < 12 and not g.has_edge(m, n):
                        g.add_edge(n, m, w=math.dist(m, n), d=math.dist(m, n))
    big = max(nx.connected_components(g), key=len)
    g = g.subgraph(big).copy()
    nodes = list(g.nodes)
    near = lambda p: min(nodes, key=lambda n: math.dist(n, p))
    src = near(FERNETTI)
    routes = {}
    for name, p in GATES.items():
        t = near(p)
        path = nx.shortest_path(g, src, t, weight="w")
        ls = LineString(path).simplify(8)
        routes[name] = {"pts": [[round(x), round(y)] for x, y in ls.coords], "km": round(ls.length / 1000, 1)}
        print(name, routes[name]["km"], "km", len(routes[name]["pts"]), "punti; fine a", round(math.dist(t, p)), "m dal varco")
    # punti traffico: ogni ~1,2 km lungo l'unione dei percorsi (tratti comuni contati una volta)
    union = unary_union([LineString(r["pts"]) for r in routes.values()])
    pts = []
    for seg in getattr(union, "geoms", [union]):
        n = max(1, int(seg.length // 1200))
        for i in range(n):
            q = seg.interpolate((i + 0.5) * seg.length / n)
            if all(math.dist((q.x, q.y), (a["x"], a["y"])) > 700 for a in pts):
                pts.append({"x": round(q.x), "y": round(q.y), "lat": round(LAT0 + q.y / KY, 5), "lon": round(LON0 + q.x / KX, 5)})
    print(len(pts), "punti traffico")
    out = {"fernetti": list(FERNETTI), "gates": GATES, "routes": routes, "points": pts}
    json.dump(out, open(os.path.join(ROOT, "pipeline", "geo", "routes.json"), "w"))


if __name__ == "__main__":
    main()
