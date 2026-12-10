"""Notizie e avvisi: RSS (AdriaPorts, Shipping Italy, Autostrade Alto Adriatico), scioperi MIT,
MeteoAlarm, comunicati viabilità Autostrade per l'Italia, infomobilità RFI.

Ogni elemento: {id, source, title, link, date, text, kind}. il campo text serve solo al filtro AI e non
viene pubblicato: sul sito vanno il titolo, il link e il riassunto scritto dall'AI.
"""
import hashlib
import re
from datetime import datetime, timedelta, timezone

import feedparser
import requests
from bs4 import BeautifulSoup

from .. import config as C
from .sinfomar import HEADERS


def _id(*parts) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]


def _get(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=40)
    r.raise_for_status()
    return r.text


def _txt(html: str) -> str:
    return BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)


JOINED = re.compile(r"^(.{12,}?[a-zà-ù0-9»”’'\)])([A-ZÀ-Ù][a-zà-ù’' ].{8,})$")


def split_title(t: str):
    """AdriaPorts mette il sottotitolo subito dopo il titolo, senza spazio: li separa."""
    t = re.sub(r"\s+", " ", t or "").strip()
    m = JOINED.match(t)
    return (m[1], m[2]) if m else (t, "")


def feeds() -> list[dict]:
    out = []
    for source, url in C.FEEDS.items():
        for e in feedparser.parse(_get(url)).entries[:30]:
            title, sub = split_title(e.title)
            out.append({"id": _id(source, e.link), "source": source, "title": title, "sub": sub, "link": e.link,
                        "date": e.get("published", ""), "text": (sub + " " + _txt(e.get("summary", ""))).strip()[:800],
                        "kind": "news"})
    return out


def scioperi() -> list[dict]:
    out, limit = [], datetime.now(timezone.utc) + timedelta(days=C.SCIOPERI_GIORNI)
    for e in feedparser.parse(_get(C.SCIOPERI_RSS)).entries:
        blob = e.title + " " + _txt(e.get("summary", ""))
        if not (re.search(C.SCIOPERI_SETTORI, blob, re.I) and re.search(C.SCIOPERI_AREA, blob, re.I)):
            continue
        m = re.search(r"Data inizio: (\d\d)/(\d\d)/(\d{4})", e.title)
        if m and datetime(int(m[3]), int(m[2]), int(m[1]), tzinfo=timezone.utc) > limit:
            continue
        out.append({"id": _id("scioperi", blob[:300]), "source": "MIT – Osservatorio scioperi",
                    "title": e.title, "link": "https://scioperi.mit.gov.it/mit2/public/scioperi",
                    "date": m and f"{m[3]}-{m[2]}-{m[1]}", "text": blob[:600], "kind": "sciopero"})
    return out


def meteo() -> list[dict]:
    out = []
    for e in feedparser.parse(_get(C.METEOALARM_ATOM)).entries:
        area = e.get("cap_areadesc", "") or e.get("title", "")
        if not re.search(C.METEO_AREA, area, re.I):
            continue
        out.append({"id": _id("meteo", e.get("id", e.title)), "source": "MeteoAlarm", "title": e.title,
                    "link": e.get("link", "https://meteoalarm.org"), "date": e.get("cap_onset", ""),
                    "text": f"{e.get('cap_event','')} {e.get('cap_severity','')} {area}",
                    "severity": e.get("cap_severity", ""), "kind": "meteo"})
    return out


def _links(url: str, href_re: str, base: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(_get(url), "html.parser")
    seen, out = set(), []
    for a in soup.find_all("a", href=re.compile(href_re)):
        t = a.get_text(" ", strip=True)
        if t and a["href"] not in seen:
            seen.add(a["href"])
            out.append((t, a["href"] if a["href"].startswith("http") else base + a["href"]))
    return out


def autostrade() -> list[dict]:
    return [{"id": _id("aspi", l), "source": "Autostrade per l'Italia", "title": t, "link": l, "date": "",
             "text": t, "kind": "strada"}
            for t, l in _links(C.ASPI_COMUNICATI, r"bulletin/view", "https://www.autostrade.it")
            if re.search(C.ASPI_ROADS, t, re.I) and not re.search(C.ASPI_EXCLUDE, t, re.I)]


def rfi() -> list[dict]:
    return [{"id": _id("rfi", l), "source": "RFI Infomobilità", "title": t, "link": l, "date": "",
             "text": t, "kind": "ferrovia"}
            for t, l in _links(C.RFI_INFOMOBILITA, r"infomobilita/aggiornamenti/", "https://www.rfi.it")
            if re.search(C.RFI_PLACES, t, re.I)]


def collect() -> dict:
    data, errors = {}, []
    for name, fn in {"news": feeds, "scioperi": scioperi, "meteo": meteo, "strade": autostrade, "ferrovia": rfi}.items():
        try:
            data[name] = fn()
        except Exception as e:
            data[name] = []
            errors.append(f"{name}: {e}")
    data["errors"] = errors
    return data
