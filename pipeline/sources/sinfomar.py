"""Sinfomar (PCS del Porto di Trieste): endpoint pubblici, senza login.

Pubblichiamo solo conteggi aggregati: le targhe dei mezzi non escono mai da qui.
"""
import re
from collections import Counter

import requests
from bs4 import BeautifulSoup

from ..config import SINFOMAR

HEADERS = {"User-Agent": "TSPort/1.0 (progetto universitario; contatto nel README)"}


def _post(path: str) -> str:
    r = requests.post(SINFOMAR + path, headers=HEADERS, timeout=40)
    r.raise_for_status()
    r.encoding = "utf-8"
    return r.text


def _cdata(xml: str) -> BeautifulSoup:
    m = re.search(r"<!\[CDATA\[(.*)\]\]>", xml, re.S)
    return BeautifulSoup(m.group(1) if m else xml, "html.parser")


def _clean_terminal(t: str) -> tuple[str, str]:
    """'SCALO LEGNAMI - PLT orm: 43' -> ('SCALO LEGNAMI - PLT', '43')"""
    parts = re.split(r"\s+orm:\s*", t.strip(), maxsplit=1)
    return parts[0].strip(), (parts[1].strip() if len(parts) > 1 else "")


def ships() -> list[dict]:
    soup = BeautifulSoup("<table>" + _post("/NaviInPorto.public") + "</table>", "html.parser")
    out = []
    for tr in soup.find_all("tr")[1:]:
        td = [c.get_text(" ", strip=True) for c in tr.find_all("td")]
        if len(td) < 7:
            continue
        terminal, berth = _clean_terminal(td[4])
        out.append({"name": td[0], "type": td[2], "agent": td[3], "terminal": terminal,
                    "berth": berth, "from": td[5], "to": td[6]})
    return out


def access_lights() -> dict:
    out = {}
    for key, path in {"Porto (AdSP)": "SemaforoAutoritaPortuale", "Punto Franco Nuovo": "SemaforoPFN",
                      "PLT": "SemaforoPLT"}.items():
        span = _cdata(_post(f"/GPF/{path}.public")).find("span")
        out[key] = (span.get("class") or ["?"])[0] if span else "?"
    return out


def fernetti() -> dict:
    soup = _cdata(_post("/GPF/MezziFermiAFernetti.public"))
    marquee = soup.find(class_="marquee")
    rows = marquee.find_all("div", class_="row", recursive=False) if marquee else []
    by_terminal, red, green = Counter(), 0, 0
    for r in rows:
        cols = r.find_all("div", recursive=False)
        if len(cols) >= 3:
            by_terminal[cols[2].get_text(strip=True)] += 1
        if r.select_one(".traffic_light .red"):
            red += 1
        elif r.select_one(".traffic_light .green"):
            green += 1
    return {"total": len(rows), "red": red, "green": green, "by_terminal": dict(by_terminal.most_common())}


def preavvisi() -> dict:
    soup = _cdata(_post("/GPF/ScaricaPreavvisiJson.public"))
    states, terminals = Counter(), Counter()
    for r in soup.select(".marquee .row"):
        cols = r.find_all("div", recursive=False)
        if len(cols) < 6:
            continue
        terminals[cols[5].get_text(strip=True)] += 1
        last = cols[-1]
        txt = last.get_text(strip=True)
        if not txt:
            txt = "ACCETTATO DALLA DOGANA" if last.select_one(".squaregreen") else "ALTRO"
        states[txt] += 1
    return {"total": sum(states.values()), "states": dict(states.most_common()),
            "by_terminal": dict(terminals.most_common())}


def collect() -> dict:
    data = {}
    for name, fn in {"ships": ships, "lights": access_lights, "fernetti": fernetti, "preavvisi": preavvisi}.items():
        try:
            data[name] = fn()
        except Exception as e:  # una fonte giù non deve fermare il sito
            data[name] = None
            data.setdefault("errors", []).append(f"Sinfomar/{name}: {e}")
    return data
