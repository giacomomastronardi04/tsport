"""Configurazione: fonti, soglie, aree. Tutto ciò che si vuole cambiare senza toccare il codice."""

SINFOMAR = "https://sinfomar.porto.trieste.it"

# Feed RSS/Atom pubblici
FEEDS = {
    "AdriaPorts": "https://www.adriaports.com/it/feed/",
    "Shipping Italy": "https://www.shippingitaly.it/feed/",
    "Autostrade Alto Adriatico": "https://www.autostradealtoadriatico.it/feed/",
}
SCIOPERI_RSS = "http://scioperi.mit.gov.it/mit2/public/scioperi/rss"
METEOALARM_ATOM = "https://feeds.meteoalarm.org/feeds/meteoalarm-legacy-atom-italy"
ASPI_COMUNICATI = "https://www.autostrade.it/it/comunicazione-e-media/comunicati-stampa-viabilita"
RFI_INFOMOBILITA = "https://www.rfi.it/it/news-e-media/infomobilita.html"

# Filtri geografici / tematici (prefiltro prima dell'AI)
ASPI_ROADS = r"\bA23\b|\bA4\b|\bA34\b|RACCORDO|TARVISIO|UDINE|PALMANOVA|GEMONA|TRIESTE|LISERT|SISTIANA|FERNETTI"; ASPI_EXCLUDE = r"MILANO|BRESCIA|BERGAMO|TORINO|VERONA|PADOVA|VICENZA|NOVARA|SERIATE|DALMINE"
RFI_PLACES = r"trieste|udine|tarvisio|gorizia|monfalcone|opicina|cervignano|pontebba|portogruaro|venezia - trieste|villa opicina"
METEO_AREA = r"friuli|venezia giulia|trieste"
SCIOPERI_SETTORI = r"Settore: (Ferroviario|Marittimo|Porti|Trasporto merci|Autotrasporto|Logistica)"
SCIOPERI_AREA = r"Nazionale|Friuli|Trieste"
SCIOPERI_GIORNI = 21  # orizzonte di scioperi da mostrare

PORT_KEYWORDS = (
    r"trieste|monfalcone|fernetti|molo vii|molo viii|molo vi\b|plt|piattaforma logistica|samer|"
    r"tmt|trieste marine terminal|siot|tal\b|oleodotto|servola|adriafer|adspmao|porto franco|"
    r"interporto|alpe adria|a4\b|a23|ra13|tarvisio|opicina|bora|acqua alta|suez|mar rosso|houthi|"
    r"ro-ro|roro|dfds|grimaldi|ekol|msc|capodistria|koper|fiume|rijeka|sciopero|ferrovi|treni merci"
)

# AIS: riquadro Golfo di Trieste (lat, lon) — sud-ovest, nord-est
AIS_BBOX = [[45.55, 13.55], [45.73, 13.90]]
# Area del porto di Trieste (le navi più a sud sono a Capodistria)
PORT_AREA = {"lat": (45.59, 45.715), "lon": (13.64, 13.87)}
AIS_MIN_LENGTH = 50          # solo navi mercantili (tipi AIS 60-89) lunghe almeno 50 m
# Fonti AIS pubblicate sul sito. AISHub vieta di passare a terzi le posizioni: resta fuori
# finché non c'è un permesso scritto (o una propria antenna che contribuisce ad AISHub).
AIS_SOURCES = ("aisstream", "station")

# Soglie indicatori
FERNETTI_GIALLO = 150   # mezzi fermi
FERNETTI_ROSSO = 300

# Coordinate indicative dei terminal (per la mappa)
TERMINALS = {
    "T.M.T.-MOLO VII": (45.6268, 13.7547),
    "TRIESTE MARINE TERMINAL": (45.6268, 13.7547),
    "SCALO LEGNAMI - PLT": (45.6205, 13.7625),
    "PLT": (45.6205, 13.7625),
    "SAMER SEAPORTS TERMINALS": (45.6330, 13.7570),
    "T.I.M.T. - MOLO VI": (45.6330, 13.7570),
    "SIOT": (45.6105, 13.7860),
    "ADRIATERMINAL": (45.6590, 13.7600),
    "TERMINAL CEREALI - PROMOLOG": (45.6370, 13.7590),
    "P.I.-CANALE NAVIGABILE": (45.6140, 13.7790),
    "PORTO INDUSTRIALE": (45.6150, 13.7720),
    "PUNTO FRANCO NUOVO": (45.6400, 13.7610),
    "FERNETTI": (45.6915, 13.8462),
}

# Tassonomia delle criticità (Mansouri et al. 2010; Mohsendokht et al. 2025, cit. in tesi Mastronardi)
CATEGORIES = {
    "naturale": "Evento naturale / meteo",
    "organizzativo": "Organizzativo / lavoro",
    "tecnologico": "Tecnologico / cyber",
    "umano": "Errore umano / incidente",
    "economico": "Economico / mercato",
    "accessibilita": "Accessibilità (mare, strada, ferro)",
    "geopolitico": "Geopolitico",
}
AFFECTS = ["Container", "Ro-Ro", "Petrolio/SIOT", "Rinfuse", "Ferrovia", "Autotrasporto/Fernetti", "Passeggeri", "Tutto il porto"]

SHORT = {"SAMER SEAPORTS TERMINALS": "Samer (Molo VI)", "T.I.M.T. - MOLO VI": "TIMT (Molo VI)", "TRIESTE MARINE TERMINAL": "TMT (Molo VII)"}

# Nomi brevi dei luoghi per la carta e per l'elenco navi
TLABEL = {"T.M.T.-MOLO VII": "Molo VII · TMT", "TRIESTE MARINE TERMINAL": "Molo VII · TMT",
          "SCALO LEGNAMI - PLT": "PLT · Scalo Legnami", "PLT": "PLT · Scalo Legnami",
          "SAMER SEAPORTS TERMINALS": "Molo VI · Samer", "T.I.M.T. - MOLO VI": "Molo VI · TIMT",
          "SIOT": "SIOT · terminal petrolifero", "ADRIATERMINAL": "Adriaterminal",
          "TERMINAL CEREALI - PROMOLOG": "Terminal cereali", "P.I.-CANALE NAVIGABILE": "Canale navigabile",
          "PORTO INDUSTRIALE": "Porto industriale", "PUNTO FRANCO NUOVO": "Punto Franco Nuovo"}

# Tipi di nave per i filtri della carta: (etichetta, regex sul tipo Sinfomar/AIS)
SHIP_CATS = [("Container", r"CONTAINER"), ("Ro-Ro", r"RO-?RO|VEHICLE|CAR CARRIER"),
             ("Cisterne", r"TANKER|CISTERNA|CHEMICAL|LPG|LNG"),
             ("Rinfuse e merci varie", r"BULK|GENERAL|CARGO|CEMENT")]

AI_MODEL = "claude-haiku-5-5"

# Varchi dei terminal (pipeline/geo/routes.json) per i camion in partenza da Fernetti
GATE_OF = [(r"PLT|SCALO LEGNAMI", "PLT"), (r"MOLO VII|T\.M\.T|TRIESTE MARINE", "Molo VII"),
           (r"MOLO VI|SAMER|T\.I\.M\.T|PUNTO FRANCO NUOVO", "Molo VI"), (r"MOLO V\b|CEREALI|PROMOLOG", "Molo V"),
           (r"SIOT", "SIOT"), (r"ADRIATERMINAL|PORTO VECCHIO", "Adriaterminal"),
           (r"INDUSTRIALE|CANALE|FREEESTE|BOSCHETTI", "FREEeste")]
# Semafori Sinfomar e dove stanno sulla carta (metri): AdSP = uscita da Fernetti verso il porto
LIGHT_AT = {"Porto (AdSP)": (4232, 5250), "Punto Franco Nuovo": (-1000, -1320), "PLT": (560, -2330)}

# Linee ferroviarie del porto: dove escono dalla carta e parole che le riconoscono nei comunicati RFI
RAIL_LINES = [
    {"id": "costiera", "n": "Trieste Centrale · linea per Venezia e Udine", "via": "Monfalcone", "at": (31, 1061),
     "re": r"Venezia|Monfalcone|Cervignano|Udine|Portogruaro|Latisana|Trieste Centrale|Bivio d'Aurisina|Aurisina"},
    {"id": "opicina", "n": "Linea per Villa Opicina e Slovenia", "via": "Villa Opicina", "at": (5582, 5080),
     "re": r"Opicina|Sesana|Sežana|Divača|Lubiana|Ljubljana|Transalpina|Fernetti"},
    {"id": "porto", "n": "Campo Marzio e parchi del porto", "via": "Campo Marzio", "at": (-753, -1240),
     "re": r"Campo Marzio|Aquilinia|Servola|porto di Trieste"},
]
RAIL_FAR = [("Pontebbana (Udine–Tarvisio)", r"Tarvisio|Pontebbana|Carnia|Gemona"), ("Gorizia–Udine", r"Gorizia|Cormons")]
