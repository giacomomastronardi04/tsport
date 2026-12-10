"""Esecuzione oraria: raccoglie, filtra, calcola gli indicatori, salva lo storico e genera il sito.

    python -m pipeline.run            # tutto
    python -m pipeline.run --build    # solo ricostruisce la pagina da data/latest.json
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import config as C
from .build import build
from .classify import classify
from .sources import ais, news, sinfomar, traffic

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
ROME = ZoneInfo("Europe/Rome")


def dial(level, value, note):
    return {"level": level, "value": value, "note": note}


def dials(s: dict, items: dict, ais_data: dict, errors: list | None = None) -> dict:
    d = {}
    failed = {e.split(":", 1)[0] for e in (errors or [])}
    lights = s.get("lights") or {}
    if lights:
        bad = [k for k, v in lights.items() if v != "green"]
        lvl = "critical" if any(lights[k] == "red" for k in bad) else ("warning" if bad else "good")
        d["accesso"] = dial(lvl, "Aperto" if not bad else "Limitato",
                            "Semafori Sinfomar: " + ", ".join(f"{k} {'verde' if v == 'green' else 'rosso' if v == 'red' else v}" for k, v in lights.items()))
    f = s.get("fernetti")
    if f:
        lvl = "critical" if f["total"] >= C.FERNETTI_ROSSO else "warning" if f["total"] >= C.FERNETTI_GIALLO else "good"
        top = ", ".join(f"{C.SHORT.get(k, k)} {v}" for k, v in list(f["by_terminal"].items())[:3])
        d["fernetti"] = dial(lvl, f"{f['total']} mezzi fermi", f"{f['red']} con semaforo rosso; diretti a {top}")
    met = items.get("meteo", [])
    sev = {m.get("severity", "").lower() for m in met}
    lvl = "critical" if sev & {"severe", "extreme"} else "warning" if met else "good"
    d["meteo"] = dial(lvl, f"{len(met)} avvisi" if met else "Nessun avviso", "MeteoAlarm, area Friuli Venezia Giulia")
    sc = items.get("scioperi", [])
    soon = [x for x in sc if x.get("date") and x["date"] <= (datetime.now(ROME) + timedelta(days=3)).strftime("%Y-%m-%d")]
    if "scioperi" in failed:
        d["scioperi"] = dial("unknown", "Non letto", "L'Osservatorio scioperi del MIT non ha risposto in questo giro")
    else:
        d["scioperi"] = dial("serious" if soon else "warning" if sc else "good",
                             f"{len(sc)} in calendario" if sc else "Nessuno",
                             f"Ferrovie, merci e porti, nazionali o FVG, prossimi {C.SCIOPERI_GIORNI} giorni")
    fe = items.get("ferrovia", [])
    d["ferrovia"] = dial("warning" if fe else "good", f"{len(fe)} avvisi" if fe else "Regolare",
                         "RFI Infomobilità, linee di Trieste, Udine, Tarvisio, Gorizia")
    st = [x for x in items.get("strade", []) if re.search(r"chius|coda|incident|blocc|neve", x["title"], re.I)
          and not re.search(r"riapert|regolar", x["title"], re.I)]
    d["strade"] = dial("warning" if st else "good", f"{len(st)} criticità" if st else "Nessuna criticità",
                       "Comunicati viabilità A4 e A23")
    n_sin = len(s.get("ships") or [])
    n_ais = len(ais_data.get("ships", []))
    d["navi"] = dial("info", f"{n_sin} navi", f"In porto o in arrivo (Sinfomar)" + (f"; {n_ais} segnali AIS nel Golfo" if n_ais else ""))
    return d


def append_history(path, row, keep_days=7):
    rows = [json.loads(l) for l in open(path)] if os.path.exists(path) else []
    rows.append(row)
    cut = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat()
    rows = [r for r in rows if r["ts"] >= cut]
    with open(path, "w") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in rows)
    return rows


def main():
    os.makedirs(DATA, exist_ok=True)
    if "--build" not in sys.argv:
        s = sinfomar.collect()
        n = news.collect()
        a = ais.collect()
        tr = traffic.collect()
        raw = n["news"] + n["scioperi"] + n["meteo"] + n["strade"] + n["ferrovia"]
        kept = classify(raw, os.path.join(DATA, "classified.json"))
        kinds = {"news": "news", "scioperi": "sciopero", "meteo": "meteo", "strade": "strada", "ferrovia": "ferrovia"}
        by_kind = {k: [i for i in kept if i["kind"] == v] for k, v in kinds.items()}
        now = datetime.now(timezone.utc)
        hist = append_history(os.path.join(DATA, "history.jsonl"), {
            "ts": now.isoformat(),
            "fernetti": (s.get("fernetti") or {}).get("total"),
            "fernetti_red": (s.get("fernetti") or {}).get("red"),
            "preavvisi": (s.get("preavvisi") or {}).get("total"),
            "ships": len(s.get("ships") or []),
        })
        latest = {
            "generated": now.isoformat(),
            "dials": dials(s, by_kind, a, n["errors"]),
            "items": kept,
            "sinfomar": s,
            "ais": a,
            "traffic": tr,
            "history": hist,
            "stats": {"checked": len(raw), "kept": len(kept),
                      "sources": len(C.FEEDS) + 5 + 1},
            "errors": (s.get("errors") or []) + n["errors"],
        }
        json.dump(latest, open(os.path.join(DATA, "latest.json"), "w"), ensure_ascii=False, indent=1)
    build(os.path.join(DATA, "latest.json"), os.path.join(ROOT, "docs", "index.html"))


if __name__ == "__main__":
    main()
