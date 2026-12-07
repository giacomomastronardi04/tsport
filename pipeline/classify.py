"""Filtro AI: tiene solo ciò che conta per il porto e scrive "cosa può significare".

- prefiltro a parole chiave (gratis) per le notizie generiche;
- l'AI viene chiamata solo sugli elementi MAI visti prima (cache in data/classified.json),
  quindi l'aggiornamento orario costa pochissimo;
- senza chiave ANTHROPIC_API_KEY il sito funziona lo stesso: titolo + link, senza riassunto.
"""
import json
import os
import re

from . import config as C

PROMPT = """Sei l'analista di un bollettino orario sulle criticità del Porto di Trieste (incluso l'interporto di
Fernetti, il terminal SIOT, la ferrovia del porto e le autostrade A4/A23/RA13).
Per ogni elemento decidi se può influire sull'operatività del porto nei prossimi giorni.
Rispondi SOLO con un array JSON, un oggetto per elemento, con le chiavi:
 id, relevant (bool), severity ("alta"|"media"|"bassa"), category (una tra: {cats}),
 affects (lista da: {affects}), summary (max 2 frasi in italiano, parole tue, non copiare il testo),
 impact (1 frase: "cosa può significare" per chi pianifica al porto).
Sii prudente: se non c'è un legame concreto con Trieste o con le sue vie di accesso, relevant=false.

Elementi:
{items}"""


def _prefilter(item: dict) -> bool:
    if item["kind"] != "news":  # scioperi, meteo, strade, ferrovia sono già filtrati per area
        return True
    return bool(re.search(C.PORT_KEYWORDS, item["title"] + " " + item["text"], re.I))


def classify(items: list[dict], cache_path: str) -> list[dict]:
    cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
    todo = [i for i in items if i["id"] not in cache and _prefilter(i)]
    for i in items:
        if i["id"] not in cache and not _prefilter(i):
            cache[i["id"]] = {"relevant": False}

    key = os.environ.get("ANTHROPIC_API_KEY")
    if todo and key:
        import anthropic
        client = anthropic.Anthropic(api_key=key)
        for chunk in (todo[k:k + 15] for k in range(0, len(todo), 15)):
            payload = [{"id": i["id"], "fonte": i["source"], "titolo": i["title"], "testo": i["text"][:600]} for i in chunk]
            msg = client.messages.create(
                model=C.AI_MODEL, max_tokens=4000,
                messages=[{"role": "user", "content": PROMPT.format(
                    cats=", ".join(C.CATEGORIES), affects=", ".join(C.AFFECTS),
                    items=json.dumps(payload, ensure_ascii=False))}])
            text = msg.content[0].text
            try:
                for r in json.loads(text[text.index("["): text.rindex("]") + 1]):
                    cache[r["id"]] = {**r, "ai": True}
            except (ValueError, KeyError):
                pass
    for i in todo:  # senza AI (o se la risposta non era valida): tieni, senza riassunto
        cache.setdefault(i["id"], {"relevant": True, "severity": "bassa", "category": None, "ai": False})

    json.dump(cache, open(cache_path, "w"), ensure_ascii=False, indent=0)
    out = []
    for i in items:
        c = cache.get(i["id"], {})
        if c.get("relevant"):
            out.append({k: v for k, v in i.items() if k != "text"} | {k: v for k, v in c.items() if k != "id"})
    order = {"alta": 0, "media": 1, "bassa": 2}
    return sorted(out, key=lambda x: order.get(x.get("severity"), 3))
