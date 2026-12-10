"""Genera docs/index.html da data/latest.json (pagina statica, nessun server)."""
import json
import os
import re
from collections import Counter, OrderedDict
from datetime import date, datetime
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import berths, ships as S
from . import config as C

ROME = ZoneInfo("Europe/Rome")
GIORNI = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
        "ottobre", "novembre", "dicembre"]
SEV = {"alta": ("high", "Alto"), "media": ("medium", "Medio"), "bassa": ("low", "Basso")}
LEVEL = {"good": ("ok", "Normale"), "info": ("ok", "Normale"), "unknown": ("unk", "Fonte non raggiungibile"),
         "warning": ("watch", "Attenzione"),
         "serious": ("alert", "Allerta"), "critical": ("alert", "Allerta")}
START = date(2026, 12, 5)


MESI3 = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]


def when(value):
    """Date ISO o RSS ("Tue, 08 Dec 2026 15:04:18 +0000") in ora italiana: "8 dic, 16:04"."""
    from email.utils import parsedate_to_datetime
    s = str(value or "").strip()
    if not s:
        return ""
    if re.fullmatch(r"\d{4}-\d\d-\d\d", s):
        y, m, d = map(int, s.split("-"))
        return f"{d} {MESI3[m - 1]}"
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(s)
        except (TypeError, ValueError):
            return s
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ROME)
    dt = dt.astimezone(ROME)
    return f"{dt.day} {MESI3[dt.month - 1]}, {dt:%H:%M}"


SOURCE_NAMES = {"news": "Notizie (AdriaPorts, Shipping Italy, Autostrade Alto Adriatico)",
                "scioperi": "Osservatorio scioperi MIT", "meteo": "MeteoAlarm",
                "strade": "Autostrade per l'Italia", "ferrovia": "RFI Infomobilità"}


def nice_error(e: str) -> str:
    name, _, why = str(e).partition(":")
    name = SOURCE_NAMES.get(name, name.replace("Sinfomar/", "Sinfomar, "))
    if re.search(r"timed out|timeout", why, re.I):
        why = "non ha risposto in tempo"
    elif m := re.search(r"\b([45]\d\d)\b", why):
        why = f"ha risposto con un errore ({m[1]})"
    else:
        why = "non raggiungibile"
    return f"{name}: {why}"


def flows(fern: dict, pre: dict) -> list:
    """Camion fermi a Fernetti raggruppati per varco di destinazione, con il percorso stradale."""
    R = json.load(open(os.path.join(berths.GEO, "routes.json")))
    out = {}
    for src, key in ((fern.get("by_terminal") or {}, "f"), (pre.get("by_terminal") or {}, "p")):
        for term, n in src.items():
            gate = next((g for rx, g in C.GATE_OF if re.search(rx, term.upper())), "Molo VII")
            o = out.setdefault(gate, {"g": gate, "f": 0, "p": 0, "terms": [], "pts": R["routes"][gate]["pts"],
                                      "km": R["routes"][gate]["km"]})
            o[key] += n
            if key == "f":
                o["terms"].append([C.SHORT.get(term, term.title()), n])
    return sorted(out.values(), key=lambda o: -o["f"])


def rail(items: list) -> list:
    rfi = [i for i in items if i["kind"] == "ferrovia"]
    strikes = [i for i in items if i["kind"] == "sciopero" and re.search(r"ferrovi|treni|merci", i["title"], re.I)]
    out = []
    for l in C.RAIL_LINES + [{"id": f"far{k}", "n": n, "re": rx, "at": None} for k, (n, rx) in enumerate(C.RAIL_FAR)]:
        iss = [{"t": i["title"], "l": i.get("link", "")} for i in rfi if re.search(l["re"], i["title"] + " " + i.get("text", ""), re.I)]
        lvl = "alert" if iss else "watch" if strikes else "ok"
        out.append({"id": l["id"], "n": l["n"], "at": l["at"], "lvl": lvl, "iss": iss,
                    "word": {"alert": "Criticità RFI", "watch": "Sciopero in calendario", "ok": "Regolare"}[lvl]})
    return out, [{"t": i["title"]} for i in strikes]


def build(src: str, dst: str):
    d = json.load(open(src))
    gen = datetime.fromisoformat(d["generated"]).astimezone(ROME)
    sin = (d.get("sinfomar") or {})
    fleet = S.build(d.get("ais") or {}, sin.get("ships") or [])
    ais = d.get("ais") or {}
    at = datetime.fromisoformat((ais.get("at") or d["generated"]).replace("Z", "+00:00"))
    arr = S.arrivals(ais, at)
    states = Counter(v["st"] for v in fleet)
    by_place = OrderedDict()
    for v in sorted(fleet, key=lambda v: v["p"]):
        by_place.setdefault(v["p"], []).append(v)
    groups = {"Ai terminal": [], "In rada": [], "Altrove nel porto": []}
    for pl, lst in sorted(by_place.items(), key=lambda kv: -len(kv[1])):
        key = "In rada" if pl.startswith("Rada") else "Altrove nel porto" if pl in ("In navigazione", "Altrove nel porto") else "Ai terminal"
        groups[key].append((pl, len(lst)))
    cats = OrderedDict((c, sum(1 for v in fleet if v["c"] == c)) for c in S.CATS)

    fern = sin.get("fernetti") or {}
    fl = flows(fern, sin.get("preavvisi") or {})
    rails, rstrikes = rail(d["items"])
    traffic = d.get("traffic") or {}
    lights = sin.get("lights") or {}
    dials = d["dials"]
    items = d["items"]
    for i in items:
        i["sev"], i["sev_label"] = SEV.get(i.get("severity"), SEV["bassa"])
        i["cat_label"] = C.CATEGORIES.get(i.get("category") or "", "")
    status = {k: {**v, "cls": LEVEL[v["level"]][0], "word": LEVEL[v["level"]][1]} for k, v in dials.items()}

    env = Environment(loader=FileSystemLoader(os.path.join(os.path.dirname(os.path.abspath(src)), "..", "templates")),
                      autoescape=select_autoescape(["html", "j2"]))
    env.filters["when"] = when
    env.filters["nice_error"] = nice_error
    html = env.get_template("index.html.j2").render(
        d=d, gen=gen, weekday=GIORNI[gen.weekday()], datestr=f"{gen.day} {MESI[gen.month - 1]} {gen.year}",
        short=f"{GIORNI[gen.weekday()][:3]} {gen.day} {MESI[gen.month - 1][:3]}", num=(gen.date() - START).days + 1,
        items=items, status=status, fern=fern, pre=sin.get("preavvisi") or {}, lights=lights, flows=fl, rails=rails, rstrikes=rstrikes, traffic=traffic,
        fleet=fleet, arr=arr, preview=ais.get("preview", ""), states=states, groups=groups, cats=cats, thresholds=(C.FERNETTI_GIALLO, C.FERNETTI_ROSSO),
        tname={**C.SHORT, "PLT": "PLT"},
        news={k: [i for i in items if i["kind"] == k] for k in ("news", "sciopero", "meteo", "strada", "ferrovia")},
        map_json={"ships": fleet, "arr": arr, "cats": S.CATS, "fern": fern.get("total", 0), "fernRed": fern.get("red", 0),
                  "trucks": berths.trucks(fern.get("total", 0), fern.get("red", 0)),
                  "flows": fl, "rails": rails, "rstrikes": rstrikes, "traffic": traffic.get("segments") or [],
                  "lights": [{"n": k, "c": v, "at": C.LIGHT_AT.get(k)} for k, v in lights.items() if C.LIGHT_AT.get(k)]},
        hist_json=[{"ts": h["ts"], "v": h["fernetti"]} for h in d.get("history", []) if h.get("fernetti") is not None],
        ais_attr=(d.get("ais") or {}).get("attribution") or "Open Waters AIS",
    )
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "w").write(html)
    return dst
