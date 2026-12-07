# TSPort — criticità del Porto di Trieste, ora per ora

Bollettino aggiornato ogni ora sulle criticità del Porto di Trieste e dell'interporto di Fernetti.
Pagina statica generata da GitHub Actions e pubblicata con GitHub Pages: gratis, senza server.

## Cosa legge, ogni ora

| Fonte | Cosa | Come |
|---|---|---|
| Sinfomar (`sinfomar.porto.trieste.it`) | Navi in porto o in arrivo, semafori di accesso (AdSP, PFN, PLT), mezzi fermi a Fernetti, preavvisi doganali | Endpoint pubblici `*.public` (POST), nessun login |
| AdriaPorts, Shipping Italy | Notizie su porti, shipping, logistica | RSS |
| Autostrade Alto Adriatico | A4 Venezia-Trieste | RSS |
| Autostrade per l'Italia | A23 Udine-Tarvisio | Pagina comunicati viabilità |
| RFI Infomobilità | Linee per Trieste, Udine, Tarvisio, Gorizia | Pagina aggiornamenti |
| Osservatorio scioperi MIT | Ferrovie, merci, porti (nazionali o FVG) | RSS |
| MeteoAlarm | Avvisi meteo Friuli Venezia Giulia | Atom (CC BY 4.0) |
| aisstream.io | Posizioni AIS nel Golfo (5 minuti di ascolto) | WebSocket, chiave gratuita |

Le targhe dei mezzi di Fernetti e dei preavvisi non vengono mai salvate né pubblicate: solo conteggi.

## Carta

`docs/geo.json` è la carta di base (© OpenStreetMap contributors, ODbL): costa, moli, aree dei terminal,
strade, quartieri, verde, boschi e ferrovie, preparata da `tools/make_geo.py` a partire dagli estratti in `data/`.
Le navi vengono da Open Waters AIS (posizione reale), arricchite con Sinfomar quando il nome coincide.
Il logo (il faro) apre i comandi della carta: tipi di nave, stato, livelli, viste rapide, schermo intero.

## Filtro AI

`pipeline/classify.py` scarta le notizie senza legame con il porto (parole chiave) e manda le altre
a Claude, che restituisce rilevanza, impatto, categoria, settori colpiti, un riassunto e la nota
«Cosa può significare». Ogni elemento viene classificato una sola volta (cache in
`data/classified.json`), quindi il costo orario è minimo. Senza chiave il sito funziona lo stesso,
con titoli e link ma senza riassunti.

Le categorie seguono la classificazione dei rischi portuali di Mansouri et al. (2010) e
Mohsendokht et al. (2025): naturale, organizzativo, tecnologico, umano, economico, accessibilità,
geopolitico.

## Messa online (circa 15 minuti)

1. Crea un repository su GitHub e carica questa cartella.
2. **Settings → Secrets and variables → Actions → New repository secret**:
   - `TOMTOM_KEY`: la chiave gratuita da https://developer.tomtom.com (traffico sulle strade dei camion; senza chiave il livello resta spento)
   - `ANTHROPIC_API_KEY`: chiave da https://console.anthropic.com (facoltativa ma consigliata)
3. **Settings → Pages**: Source «Deploy from a branch», branch `main`, cartella `/docs`.
4. **Actions → Aggiornamento orario → Run workflow** per il primo giro. Poi parte da solo ogni ora.

Prova in locale: `pip install -r requirements.txt && python -m pipeline.run`, poi apri `docs/index.html`.

## Da regolare

- `pipeline/config.py`: fonti, parole chiave, soglie di Fernetti (oggi 150 / 300 mezzi fermi),
  riquadro AIS, coordinate dei terminal.
- Le soglie di Fernetti vanno ricalibrate dopo una o due settimane di storico (`data/history.jsonl`).

## Buone pratiche

- Una richiesta all'ora per fonte, con User-Agent che identifica il progetto.
- Per le testate si pubblicano titolo, link e un riassunto scritto dall'AI con parole proprie; mai il testo dell'articolo.
  Haven Daily ha chiesto il permesso alle testate: è buona cosa fare lo stesso con AdriaPorts.

## Camion, traffico e ferrovia

- **Flussi dei camion**: i camion fermi a Fernetti (Sinfomar, solo conteggi) vengono raggruppati per varco di destinazione e disegnati lungo il percorso stradale calcolato sulla rete OSM della carta (`python -m tools.make_routes`, scrive `pipeline/geo/routes.json`). Lo spessore della linea è proporzionale al numero di camion. I semafori Sinfomar compaiono sui varchi.
- **Traffico**: `pipeline/sources/traffic.py` legge da TomTom Traffic Flow velocità attuale e velocità libera in ~30 punti lungo quei percorsi, una volta all'ora (dentro la quota gratuita). Verde ≥ 80% della velocità libera, arancio 50–80%, rosso sotto il 50%.
- **Ferrovia**: le posizioni dei treni merci non sono pubbliche. Lo stato delle linee che servono il porto viene dai comunicati RFI Infomobilità (parole chiave per linea in `config.RAIL_LINES`) e dal calendario scioperi.
