"""Costruisce la carta di base di TSPort da estratti OpenStreetMap (© OpenStreetMap contributors, ODbL).

Ingressi (metri attorno a ORIGIN, x verso est, y verso nord; formato classe|nome|x0,y0;dx,dy;...):
  data/osm_compact_*.txt  costa, moli, aree portuali, binari, grande viabilità
  data/osm_rich.txt       strade, quartieri, zone industriali, boschi, verde, acque interne (classe|x0,y0;...)
Uscite:
  docs/geo.json           la carta, caricata dalla pagina (linee codificate a differenze, interi in metri)
  pipeline/geo/*.wkt/json geometrie usate dalla pipeline (terraferma, aree dei terminal, piazzale di Fernetti)

Da rilanciare solo se cambiano gli estratti: python -m tools.make_geo
"""
import json
import math
import os

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import linemerge, polygonize, unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGIN = (45.65, 13.77)
KX = 111320 * math.cos(math.radians(ORIGIN[0]))
KY = 111132
BBOX = (13.69, 45.595, 13.87, 45.703)
SEA_SEEDS = [(45.64, 13.70), (45.68, 13.70), (45.62, 13.74)]
CLASSES = {"c": "coast", "p": "pier", "l": "land:industrial", "r": "rail", "t": "road:trunk", "m": "road:motorway"}
LABEL = {"Molo VII": "Molo VII", "HHLA PLT Italy": "PLT", "Scalo Legnami": "Scalo Legnami",
         "Trieste-Ingolstadt pipeline terminal (SIOT)": "SIOT", "Adria Terminal - G.M.T. Steinweg": "Adriaterminal",
         "Punto Franco Vecchio": "Porto Vecchio", "Molo V": "Molo V", "Molo VI": "Molo VI",
         "Arsenale San Marco": "Arsenale", "Punto Franco Oli Minerali": "Punto Franco Oli Minerali",
         "Interporto di Trieste Giacomo Borruso": "Interporto di Fernetti", "FREEeste": "FREEeste"}


def to_m(lat, lon):
    return ((lon - ORIGIN[1]) * KX, (lat - ORIGIN[0]) * KY)


def parse(line, named=True):
    parts = line.strip().split("|")
    c, n, pts = (parts[0], parts[1], parts[2]) if named else (parts[0], "", parts[1])
    x = y = 0
    g = []
    for i, pair in enumerate(pts.split(";")):
        a, b = map(int, pair.split(","))
        x, y = (a, b) if i == 0 else (x + a, y + b)
        g.append((x, y))
    return c, n, g


def enc(coords):
    """[x0, y0, dx1, dy1, ...] interi: compatto e veloce da decodificare nella pagina."""
    out, px, py = [], 0, 0
    for i, (x, y) in enumerate(coords):
        x, y = round(x), round(y)
        out += [x, y] if i == 0 else [x - px, y - py]
        px, py = x, y
    return out


def rings(geom, min_area=50):
    out = []
    for p in ([geom] if geom.geom_type == "Polygon" else list(getattr(geom, "geoms", []))):
        if p.is_empty or p.geom_type != "Polygon" or p.area < min_area:
            continue
        out.append(enc(p.exterior.coords))
        out += [enc(r.coords) for r in p.interiors if Polygon(r).area > 200]
    return out


def lines(geoms, tol, min_len=20):
    out = []
    for g in geoms:
        for part in getattr(g, "geoms", [g]):
            if part.geom_type == "LineString" and part.length > min_len:
                out.append(enc(part.simplify(tol).coords))
    return out


def main():
    ways = []
    for name in sorted(os.listdir(os.path.join(ROOT, "data"))):
        if name.startswith("osm_compact_"):
            for line in open(os.path.join(ROOT, "data", name)):
                if line.strip():
                    c, n, g = parse(line)
                    ways.append({"c": CLASSES[c], "n": n, "g": g})
    w, s, e, n = BBOX
    frame = box(*to_m(s, w), *to_m(n, e))

    # terra e mare dalla linea di costa; moli e dighe si aggiungono alla terraferma
    coast = [LineString(x["g"]) for x in ways if x["c"] == "coast" and len(x["g"]) > 1]
    pieces = list(polygonize(unary_union([linemerge(unary_union(coast)), frame.exterior])))
    seeds = [Point(*to_m(*p)) for p in SEA_SEEDS]
    land = unary_union([p for p in pieces if frame.contains(p.representative_point())
                        and not any(p.contains(sd) for sd in seeds)])
    piers = []
    for x in ways:
        if x["c"] == "pier" and len(x["g"]) > 2:
            g = x["g"]
            piers.append(Polygon(g).buffer(0) if g[0] == g[-1] and len(g) > 3 else LineString(g).buffer(4, cap_style=2))
    land_all = unary_union([land] + piers).intersection(frame).simplify(1.5)
    sea = frame.difference(land_all)

    # linee d'acqua parallele alla costa, sempre più rade verso il largo (arrotondate, non a gradini)
    water = []
    for i, d in enumerate([110, 260, 450, 680, 950, 1260]):
        ring = land_all.buffer(d, quad_segs=8).boundary.intersection(sea).simplify(4 + i * 3)
        water.append([enc(p.coords) for p in getattr(ring, "geoms", [ring]) if p.geom_type == "LineString" and p.length > 900])

    # aree dei terminal
    areas, area_wkt, fernetti = [], [], None
    for x in ways:
        if x["c"] == "land:industrial" and x["n"] in LABEL and len(x["g"]) > 3:
            pg = Polygon(x["g"]).buffer(0)
            c = pg.representative_point()
            areas.append({"n": LABEL[x["n"]], "r": rings(pg.simplify(3)), "x": round(c.x), "y": round(c.y)})
            area_wkt.append({"n": LABEL[x["n"]], "wkt": pg.simplify(3).wkt})
            if x["n"].startswith("Interporto"):
                fernetti = pg

    # strati ricchi: strade, quartieri, verde, boschi, acque interne
    layers = {k: [] for k in ("wood", "green", "urban", "ind", "lake", "h1", "h2", "h3")}
    for line in open(os.path.join(ROOT, "data", "osm_rich.txt")):
        if not line.strip():
            continue
        c, _, g = parse(line, named=False)
        if len(g) < 2:
            continue
        if c in ("h1", "h2", "h3"):
            ln = LineString(g).intersection(frame)
            if not ln.is_empty:
                layers[c] += lines([ln], 0.5, 8)
        else:
            if len(g) < 4 or g[0] != g[-1]:
                continue
            pg = Polygon(g).buffer(0).intersection(frame)
            if c in ("wood", "green", "urban", "ind"):
                pg = pg.intersection(land_all.buffer(5))
            layers["lake" if c == "water" else c] += rings(pg, 400 if c == "urban" else 150)

    names = [{"n": nm, "x": x, "y": y, "k": k} for nm, x, y, k in [
        ("Trieste", -150, 250, "city"), ("Muggia", -260, -5300, "town"), ("Opicina", 1250, 4150, "town"),
        ("Barcola", -1900, 2700, "town"), ("Servola", 950, -1500, "town"), ("Zaule", 2600, -3700, "town"),
        ("Golfo di Trieste", -5400, -2900, "sea"), ("Baia di Muggia", 1300, -4500, "sea"),
        ("Vallone di Muggia", -1400, -4400, "sea")]]

    # Adriatico a bassa risoluzione, per seguire le navi in arrivo; dentro il Golfo vale la carta dettagliata
    from shapely.geometry import shape
    from shapely.ops import transform
    adr = unary_union([shape(g) for g in json.load(open(os.path.join(ROOT, "data", "adriatic_land.json")))])
    adr = transform(lambda lon, lat, z=None: to_m(lat, lon), adr).buffer(0).difference(frame)
    from shapely.geometry import box as _box
    gulf = _box(-75000, -75000, 60000, 40000)             # Golfo di Trieste e Istria: contorno fine
    adr = unary_union([adr.intersection(gulf).simplify(25), adr.difference(gulf).simplify(200)]).buffer(1).buffer(-1)
    world = [round(v) for v in to_m(39.3, 11.8)] + [round(v) for v in to_m(46.2, 20.4)]

    geo = {"origin": ORIGIN, "adriatic": [enc(q.exterior.coords) for q in getattr(adr, "geoms", [adr]) if q.geom_type == "Polygon" and q.area > 150_000], "world": world, "frame": [round(v) for v in frame.bounds], "land": rings(land_all), "water": water,
           "areas": areas, "names": names, "layers": layers,
           "rail": lines([LineString(x["g"]) for x in ways if x["c"] == "rail" and len(x["g"]) > 1], 2),
           "attribution": "© OpenStreetMap contributors (ODbL)"}
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    json.dump(geo, open(os.path.join(ROOT, "docs", "geo.json"), "w"), separators=(",", ":"))
    gdir = os.path.join(ROOT, "pipeline", "geo")
    os.makedirs(gdir, exist_ok=True)
    open(os.path.join(gdir, "land.wkt"), "w").write(land_all.wkt)
    json.dump(area_wkt, open(os.path.join(gdir, "areas.json"), "w"))
    json.dump({"frame": geo["frame"], "areas": [{k: a[k] for k in ("n", "x", "y")} for a in areas]},
              open(os.path.join(gdir, "trieste.json"), "w"))
    if fernetti is not None:
        open(os.path.join(gdir, "fernetti.wkt"), "w").write(fernetti.wkt)
    print("geo.json", os.path.getsize(os.path.join(ROOT, "docs", "geo.json")) // 1024, "KB;",
          {k: len(v) for k, v in layers.items()})


if __name__ == "__main__":
    main()
