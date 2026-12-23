#!/usr/bin/env python3
"""The real running season for CalcioM's live start, from free sources.

    python3 -I tools/saisonstand.py --quellen [world.json]   -> pakete/live-quellen/live/quellen.json
    python3 -I tools/saisonstand.py [world.json]             -> pakete/echte-saison-live/live/ergebnisse.json

--quellen: where the live start reads (addresses only, no data) and the lists that turn a source's club name into the
FL27 club number of CalcioM's world, matched against the world's clubs of the same country and tier; a name that is not
unambiguous is left out and printed.
Default: results, tables, deductions, top scorers and assists of the Wikipedia leagues (CC BY-SA 4.0) with the world's club
numbers; the day of a result comes from the realistic fixture list where it has the pairing (else none). Run daily by
.github/workflows/saisonstand.yml. Players are kept by name only: CalcioM matches them to its squads (club + surname +
initial) and leaves out who is not unambiguous."""
import json, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
WELT = Path(ARGS[0]) if ARGS else ROOT / "tools/welt-vereine.json"  # club numbers and names of the FL27 world (from CalcioM assets/world.json)
ZIEL = ROOT / "pakete/live-quellen/live/quellen.json"
PAKET = ROOT / "pakete/echte-saison-live/live/ergebnisse.json"
PLAN = ROOT / "pakete/realistischer-spielplan/spielplan.json"
UA = "CalcioM-Saisonstand/1.0 (football manager data pack builder; ~1 req/s)"
SAISON = 2026  # start year of the running season

# OpenLigaDB (ODbL, no key): shortcut per league of the world
OLDB = [("bl1", "Deutschland", 1), ("bl2", "Deutschland", 2), ("bl3", "Deutschland", 3), ("pl", "England", 1), ("ERE", "Niederlande", 1)]
# Wikipedia (CC BY-SA): season article and its table template, %s = "2026–27"
WIKI = [("Spanien", 1, "%s La Liga"), ("Italien", 1, "%s Serie A"), ("Frankreich", 1, "%s Ligue 1"), ("Portugal", 1, "%s Primeira Liga"),
        ("England", 2, "%s EFL Championship"), ("Niederlande", 1, "%s Eredivisie"), ("England", 1, "%s Premier League"),
        ("Deutschland", 1, "%s Bundesliga"), ("Spanien", 2, "%s Segunda División"), ("Italien", 2, "%s Serie B"),
        ("Frankreich", 2, "%s Ligue 2"), ("Belgien", 1, "%s Belgian Pro League"), ("Schottland", 1, "%s Scottish Premiership"),
        ("Türkei", 1, "%s Süper Lig"), ("Österreich", 1, "%s Austrian Football Bundesliga"), ("Schweiz", 1, "%s Swiss Super League")]
# national cups on Wikipedia (CC BY-SA): country, kind ("pokal" the cup, "ligapokal" the league cup), article
POKALE = [("Deutschland", "pokal", "%s DFB-Pokal"), ("England", "pokal", "%s FA Cup"), ("England", "ligapokal", "%s EFL Cup"),
          ("Spanien", "pokal", "%s Copa del Rey"), ("Italien", "pokal", "%s Coppa Italia"), ("Frankreich", "pokal", "%s Coupe de France"),
          ("Niederlande", "pokal", "%s KNVB Cup"), ("Portugal", "pokal", "%s Taça de Portugal"), ("Belgien", "pokal", "%s Belgian Cup"),
          ("Schottland", "pokal", "%s Scottish Cup"), ("Türkei", "pokal", "%s Turkish Cup"), ("Österreich", "pokal", "%s Austrian Cup"),
          ("Schweiz", "pokal", "%s Swiss Cup")]
# OpenLigaDB cups read live by CalcioM: shortcut, kind (0 national cup, 1 Champions League, 2 Europa League, 3 Conference League), country
OLDB_POKALE = [("ucl", 1, ""), ("uel2026", 2, ""), ("uecl2026", 3, ""), ("dfb", 0, "Deutschland")]
# ESPN's unofficial JSON (CalcioM reads it only with the "Extended" switch, locally): league codes; `kader`: the leagues
# whose club rosters (season figures, assists) are read too, the rest only their matches
ESPN = [("eng.1", "England", 1), ("eng.2", "England", 2), ("eng.3", "England", 3), ("ger.1", "Deutschland", 1), ("ger.2", "Deutschland", 2),
        ("ger.3", "Deutschland", 3), ("esp.1", "Spanien", 1), ("esp.2", "Spanien", 2), ("ita.1", "Italien", 1), ("ita.2", "Italien", 2),
        ("fra.1", "Frankreich", 1), ("fra.2", "Frankreich", 2), ("ned.1", "Niederlande", 1), ("por.1", "Portugal", 1), ("bel.1", "Belgien", 1),
        ("tur.1", "Türkei", 1), ("sco.1", "Schottland", 1), ("aut.1", "Österreich", 1), ("sui.1", "Schweiz", 1), ("gre.1", "Griechenland", 1),
        ("den.1", "Dänemark", 1), ("usa.1", "USA", 1), ("bra.1", "Brasilien", 1), ("arg.1", "Argentinien", 1), ("ksa.1", "Saudi-Arabien", 1)]
ESPN_KADER = ["eng.1", "ger.1", "esp.1", "ita.1", "fra.1"]
# Transfermarkt's injured players per league (read by CalcioM at every live start, locally)
TM = [("GB1", "England", 1), ("GB2", "England", 2), ("L1", "Deutschland", 1), ("L2", "Deutschland", 2), ("L3", "Deutschland", 3),
      ("ES1", "Spanien", 1), ("ES2", "Spanien", 2), ("IT1", "Italien", 1), ("IT2", "Italien", 2), ("FR1", "Frankreich", 1), ("FR2", "Frankreich", 2),
      ("NL1", "Niederlande", 1), ("PO1", "Portugal", 1), ("BE1", "Belgien", 1), ("TR1", "Türkei", 1), ("SC1", "Schottland", 1),
      ("A1", "Österreich", 1), ("C1", "Schweiz", 1), ("GR1", "Griechenland", 1), ("DK1", "Dänemark", 1)]
# Sofascore unique tournament ids (only read with the "Extended" switch, locally)
SOFA = [(17, "England", 1), (18, "England", 2), (35, "Deutschland", 1), (44, "Deutschland", 2), (8, "Spanien", 1), (54, "Spanien", 2),
        (23, "Italien", 1), (53, "Italien", 2), (34, "Frankreich", 1), (182, "Frankreich", 2), (37, "Niederlande", 1), (238, "Portugal", 1),
        (38, "Belgien", 1), (36, "Schottland", 1), (52, "Türkei", 1), (45, "Österreich", 1), (215, "Schweiz", 1), (39, "Dänemark", 1),
        (185, "Griechenland", 1), (242, "USA", 1), (325, "Brasilien", 1), (155, "Argentinien", 1), (955, "Saudi-Arabien", 1), (196, "Japan", 1)]
# names the matching cannot settle (source name -> world name)
FEST = {"Bayern Munich": "Bayern München", "FC Bayern Munich": "Bayern München", "FC Arsenal": "Arsenal FC", "FC Liverpool": "Liverpool FC", "Sunderland": "Sunderland AFC", "1. FC Köln": "FC Köln",
        "Athletic Bilbao": "Athletic Club", "Inter Milan": "Inter", "AC Milan": "Milan",
        "Brest": "Stade Brestois", "Lyon": "Olympique Lyonnais", "Rennes": "Stade Rennais FC", "Celta B": "RC Celta Fortuna",
        "Laval": "Stade Lavallois", "Royal Charleroi SC": "RSC Charleroi", "Club Brugge": "Club Brugge KV", "Amedspor": "Amed SK",
        "Kasımpaşa": "Kasimpaşa SK", "Kasımpaşa S.K.": "Kasimpaşa SK", "Austria Wien": "FK Austria Vienna", "FK Austria Wien": "FK Austria Vienna"}

# European clubs under their German names on OpenLigaDB (source name -> world name)
FEST_EURO = {"Inter Mailand": "Inter Milan", "AS Rom": "AS Roma", "AC Mailand": "AC Milan", "Juventus Turin": "Juventus FC",
             "Atalanta Bergamo": "Atalanta BC", "Benfica Lissabon": "SL Benfica", "Sporting Braga": "Sporting Braga", "Sporting CP": "Sporting CP",
             "FC Porto": "FC Porto", "Paris St. Germain": "Paris Saint-Germain", "Olympique Lyon": "Olympique Lyonnais",
             "Olympique Marseille": "Olympique Marseille", "Stade Rennes": "Stade Rennais FC", "FC Brügge": "Club Brugge KV",
             "Celtic Glasgow": "Celtic FC", "Galatasaray Istanbul": "Galatasaray SK", "Fenerbahçe SK": "Fenerbahçe SK",
             "FC Arsenal": "Arsenal FC", "FC Liverpool": "Liverpool FC", "Atletico Madrid": "Atlético Madrid", "Celta Vigo": "Celta de Vigo",
             "Manchester United FC": "Manchester United", "FC Red Bull Salzburg": "RB Salzburg", "SK Puntigamer Sturm Graz": "SK Sturm Graz",
             "FC Kopenhagen": "FC København", "Slavia Prag": "Slavia Prague", "Sparta Prag": "AC Sparta Prague",
             "FC Bayern München": "Bayern München", "Bayern Munich": "Bayern München"}

_letzt = [0.0]
def holen(url):
    for versuch in range(5):
        time.sleep(max(0, 1.05 - (time.time() - _letzt[0]))); _letzt[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r: return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            print("  429, warte", file=sys.stderr, flush=True); time.sleep(20 * (versuch + 1))
    raise RuntimeError("gave up: " + url[:120])
def wikitext(titel):
    q = urllib.parse.urlencode(dict(action="parse", page=titel, prop="wikitext", format="json", formatversion=2, redirects=1))
    j = holen("https://en.wikipedia.org/w/api.php?" + q)
    return j.get("parse", {}).get("wikitext", "")

FUELL = {"fc", "cf", "afc", "sc", "ac", "as", "ss", "us", "cd", "ud", "sd", "rc", "club", "de", "the", "football", "futbol", "calcio",
         "f", "c", "a", "s", "if", "fk", "sk", "bk", "cp", "ec", "se", "sv", "vfl", "vfb", "tsg", "1", "sad", "rcd", "ca", "1899", "04", "05", "07"}
def toks(s): return re.sub(r"[^a-z0-9 ]+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).split()
def kern(s): return frozenset(t for t in toks(s) if t not in FUELL)

w = json.load(open(WELT))
ligen = w["leagues"]
def land_stufe(name):  # world league names are "<Land> <Stufe>" in the built-in world; the keys carry no country
    m = re.match(r"(.+) (\d)$", name); return (m.group(1), int(m.group(2))) if m else (name, 1)
vereine = [(t["id"], t["name"], *land_stufe(ligen[t["league"]]["name"])) for t in w["teams"] if 0 <= t.get("league", -1) < len(ligen)]

def finden(name, land, stufe, streng=False):
    """The world's club number for a source name: same tier first, then the country; unique or None. `streng`: no match
    on a single shared word (cups: amateur clubs share words like "St." with real ones)."""
    if name in FEST:
        hit = [v[0] for v in vereine if v[1] == FEST[name]]
        if len(hit) == 1: return hit[0]
    k = kern(name)
    if not k: return None
    for kreis in ([v for v in vereine if v[2] == land and v[3] == stufe], [v for v in vereine if v[2] == land]):
        # strict: a short world name inside a longer source name only with two words ("FC Köln" is not "Viktoria Köln")
        teil = (lambda kk: k <= kk or (kk <= k and len(kk) >= 2)) if streng else (lambda kk: kk <= k or k <= kk)
        for test in (lambda kk: kk == k, teil, lambda kk: len(kk & k) >= 1)[:2 if streng else 3]:
            hit = {v[0] for v in kreis if kern(v[1]) and test(kern(v[1]))}
            if len(hit) == 1: return hit.pop()
            if len(hit) > 1: break
    return None

def finden_welt(name):
    """The same for a club of any country (European cups): unique or None."""
    name = name.strip()
    for n in (FEST_EURO.get(name), FEST.get(name)):
        hit = [v[0] for v in vereine if n and v[1] == n]
        if len(hit) == 1: return hit[0]
    k = kern(name)
    if not k: return None
    for test in (lambda kk: kk == k, lambda kk: kk <= k or k <= kk):
        hit = {v[0] for v in vereine if kern(v[1]) and test(kern(v[1]))}
        if len(hit) == 1: return hit.pop()
        if len(hit) > 1: return None
    return None

def artikel_text(titel):
    """The season article and, where it only calls one, its table template."""
    t = wikitext(titel)
    if "#invoke:Sports table" in t and "name_" in t: return t
    m = re.search(r"\{\{(\d{4}–\d{2}[^|}]*?table)", t)
    return t + "\n" + wikitext("Template:" + m.group(1)) if m else t

def namen_der_tabelle(text):
    """code -> (link target, shown name) of a Sports table."""
    return {c: (z.strip(), (a or z).strip()) for c, z, a in re.findall(r"\|\s*name_([^\W_]+)\s*=\s*(?:\{\{nowrap\|)?\[\[([^|\]]+)(?:\|([^\]]+))?\]\]", text)}

# club codes with letters beyond A-Z count too (BEŞ, KÖL, ZÜR: their matches were left out)
assert namen_der_tabelle("| name_BEŞ = [[Beşiktaş J.K.|Beşiktaş]]\n|name_STE={{nowrap|[[AS Saint-Étienne|Saint-Étienne]]}}") == {"BEŞ": ("Beşiktaş J.K.", "Beşiktaş"), "STE": ("AS Saint-Étienne", "Saint-Étienne")}

jahr = f"{SAISON}–{(SAISON + 1) % 100:02d}"

def quellen_bauen():
    zuordnung, offen = {}, []
    def merken(name, land, stufe):
        nr = finden(name, land, stufe)
        if nr is None: offen.append(f"{land} {stufe}: {name}")
        else: zuordnung[f"{land}|{name}"] = nr
    for kurz, land, stufe in OLDB:
        for t in holen(f"https://api.openligadb.de/getavailableteams/{kurz}/{SAISON}"): merken(t["teamName"], land, stufe)
    for kurz, art, land in OLDB_POKALE:
        for t in holen(f"https://api.openligadb.de/getavailableteams/{kurz}/{SAISON}"):
            n = t["teamName"].strip()
            nr = finden(n, land, 1) if land else finden_welt(n)
            if nr is None: offen.append(f"{kurz}: {n}")
            else: zuordnung[f"{land or 'Europa'}|{n}"] = nr
    for land, stufe, art in WIKI:
        for ziel, anzeige in namen_der_tabelle(artikel_text(art % jahr)).values():
            merken(anzeige, land, stufe); merken(ziel, land, stufe)
    quellen = {
        "saison": SAISON,
        "openligadb": {"adresse": "https://api.openligadb.de", "lizenz": "OpenLigaDB, ODbL 1.0", "ligen": [{"kuerzel": k, "land": l, "stufe": s} for k, l, s in OLDB],
                       "pokale": [{"kuerzel": k, "art": a, "land": l} for k, a, l in OLDB_POKALE]},
        "wikipedia": {"lizenz": "Wikipedia, CC BY-SA 4.0", "ligen": [{"land": l, "stufe": s, "artikel": a % jahr} for l, s, a in WIKI]},
        "espn": {"adresse": "https://site.api.espn.com/apis/site/v2/sports/soccer", "ligen": [{"kuerzel": k, "land": l, "stufe": s} for k, l, s in ESPN], "kader": ESPN_KADER},
        "transfermarkt": {"adresse": "https://www.transfermarkt.com", "ligen": [{"kuerzel": k, "land": l, "stufe": s} for k, l, s in TM]},
        "sofascore": {"adresse": "https://api.sofascore.com/api/v1", "ligen": [{"id": i, "land": l, "stufe": s} for i, l, s in SOFA]},
        "vereine": dict(sorted(zuordnung.items())),
    }
    ZIEL.parent.mkdir(parents=True, exist_ok=True)
    ZIEL.write_text(json.dumps(quellen, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(zuordnung)} Namen zugeordnet, {len(offen)} offen")
    for o in offen: print("  offen:", o)

MONATE = {m: i + 1 for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"])}
def stand_von(text):
    m = re.search(r"\{\{[Uu]pdated\|(\d{1,2}) (\w+) (\d{4})", text)
    return f"{m.group(3)}-{MONATE[m.group(2)]:02d}-{int(m.group(1)):02d}" if m and m.group(2) in MONATE else None

def ohne_markup(s):
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r'^\s*(?:(?:align|style|rowspan|colspan)\s*=\s*"?[^"|]*"?\s*)+\|', "", s.strip())
    return s.replace("'''", "").strip()

def rangliste(text, ueberschrift):
    """Rows (player, club, number) of a 'Top goalscorers'/'Top assists' wikitable; a rowspan number carries down."""
    m = re.search(r"=+\s*" + ueberschrift + r"\s*=+(.*?)\n\|\}", text, re.S)
    if not m: return []
    zahl, raus = None, []
    for z in m.group(1).split("\n|-")[1:]:
        zellen = [c for c in re.split(r"\n\||\|\|", "\n" + z.strip()) if c.strip() and not c.startswith("!")]
        i = next((k for k, c in enumerate(zellen) if "[[" in c and re.search(r"flag", c, re.I)), None)
        if i is None: continue
        name = ohne_markup(re.sub(r"\{\{#invoke:flag\|icon\|[^}]*\}\}|\{\{flag(?:icon)?\|[^}]*\}\}", "", zellen[i]))
        rest = [ohne_markup(c) for c in zellen[i + 1:]]
        if not rest or not name: continue
        zahlen = [int(x) for x in rest[1:] if x.isdigit()]
        if zahlen: zahl = zahlen[-1]
        if zahl is not None: raus.append((name, rest[0], zahl))
    return raus

def vorlagen(text, namen):
    """(position, body) of every template whose name is in `namen`, braces balanced."""
    for m in re.finditer(r"\{\{\s*(" + "|".join(namen) + r")\s*\|", text, re.I):
        tiefe, i = 0, m.start()
        while i < len(text):
            if text.startswith("{{", i): tiefe += 1; i += 2; continue
            if text.startswith("}}", i):
                tiefe -= 1; i += 2
                if tiefe == 0: break
                continue
            i += 1
        yield m.start(), text[m.end():i - 2]

def felder(body):
    """name=value pairs of a template body, split on | outside links and templates."""
    teile, tiefe, start = [], 0, 0
    for i, ch in enumerate(body):
        if body.startswith(("{{", "[["), i): tiefe += 1
        elif body.startswith(("}}", "]]"), i): tiefe -= 1
        elif ch == "|" and tiefe == 0: teile.append(body[start:i]); start = i + 1
    teile.append(body[start:])
    return {k.strip().lower(): v.strip() for k, _, v in (t.partition("=") for t in teile) if _}

def datum(s):
    m = re.search(r"[Ss]tart date[^|]*\|(\d{4})\|(\d{1,2})\|(\d{1,2})", s)
    if m: return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = re.search(r"(\d{1,2}) (\w+) (\d{4})", s)
    return f"{m.group(3)}-{MONATE[m.group(2)]:02d}-{int(m.group(1)):02d}" if m and m.group(2) in MONATE else None

def verein(s):
    return re.sub(r"\s*\((?:\d+|[A-Z]{1,4})\)\s*$", "", ohne_markup(re.sub(r"\{\{(?:flagicon|flag)[^}]*\}\}", "", s))).strip()

def torschuetzen(s, heim):
    """(side, name, goals) from a goals1/goals2 list; own goals left out."""
    raus = []
    for zeile in s.split("\n"):
        n = re.search(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", zeile)
        if not n: continue
        tore = 0
        for g in re.findall(r"\{\{\s*goal\s*\|([^}]*)\}\}", zeile, re.I):
            teile = [t.strip() for t in g.split("|")]
            for i, t in enumerate(teile):
                if re.match(r"^\d+(\+\d+)?$", t) and not (i + 1 < len(teile) and re.search(r"o\.?g", teile[i + 1], re.I)): tore += 1
        if tore: raus.append([heim, n.group(1).strip(), tore])
    return raus

RUNDE = re.compile(r"round|final|play-?off|last \d+|stage|preliminary", re.I)
NICHT = re.compile(r"draw|summary|matches|leg|group|section|ties|bracket|statistic|scorer|reference|note|format|schedule|team|date", re.I)

def pokal(text, land):
    """Rounds of a cup article: the Football boxes in order, under the last heading that names a round."""
    kopf = [(m.start(), m.group(1).strip()) for m in re.finditer(r"^=+\s*(.*?)\s*=+\s*$", text, re.M)]
    runden, stand = [], None
    for pos, body in vorlagen(text, ["football ?box collapsible", "footballbox collapsible", "football ?box"]):
        name = next((n for p, n in reversed(kopf) if p < pos and RUNDE.search(n) and not NICHT.search(n)), None)
        if not name: continue
        f = felder(body)
        hn, an = verein(f.get("team1", "")), verein(f.get("team2", ""))
        if not hn or not an: continue
        tor = re.search(r"(\d+)\s*[–-]\s*(\d+)", ohne_markup(re.sub(r"\{\{\s*score link[^|]*\|[^|]*\|", "", f.get("score", ""))))
        elf = re.search(r"(\d+)\s*[–-]\s*(\d+)", ohne_markup(f.get("penaltyscore", "")))
        tag = datum(f.get("date", ""))
        if tor and tag: stand = max(stand or tag, tag)
        if not runden or runden[-1]["name"] != name: runden.append({"name": ohne_markup(name), "spiele": []})
        hnr, anr = finden(hn, land, 1, True), finden(an, land, 1, True)
        runden[-1]["spiele"].append([hn, an, hnr, anr, int(tor.group(1)) if tor else None, int(tor.group(2)) if tor else None, tag,
                                     int(elf.group(1)) if elf and tor else None, int(elf.group(2)) if elf and tor else None,
                                     torschuetzen(f.get("goals1", ""), True) + torschuetzen(f.get("goals2", ""), False) if tor else []])
    return runden, stand

OLDB_FELDER = {"team1": ("teamName", "teamId"), "team2": ("teamName", "teamId"), "group": ("groupName", "groupOrderID"),
               "matchResults": ("resultTypeID", "pointsTeam1", "pointsTeam2"),
               "goals": ("scoreTeam1", "scoreTeam2", "scoringTeamId", "isOwnGoal", "goalGetterName", "matchMinute")}
def schmal(s):
    """An OpenLigaDB match with only what CalcioM's live start reads."""
    aus = {k: s.get(k) for k in ("matchDateTime", "matchIsFinished")}
    for k, felder in OLDB_FELDER.items():
        v = s.get(k)
        aus[k] = [{f: x.get(f) for f in felder} for x in v or []] if isinstance(v, list) or k in ("matchResults", "goals") else {f: (v or {}).get(f) for f in felder}
    return aus
assert schmal({"team1": {"teamName": "A", "teamIconUrl": "x"}, "goals": None, "matchIsFinished": True}) == {"matchDateTime": None, "matchIsFinished": True,
    "team1": {"teamName": "A", "teamId": None}, "team2": {"teamName": None, "teamId": None}, "group": {"groupName": None, "groupOrderID": None}, "matchResults": [], "goals": []}

def tabelle(text, namen):
    """[club, played, won, drawn, lost, goals, against, points] per club of a Sports table that holds the figures itself,
    points without deductions (those are in `abzug`); [] when a club lacks a figure or wins and losses don't match."""
    z = {}
    for feld, c, v in re.findall(r"\|\s*(win|draw|loss|gf|ga)_([^\W_]+)\s*=\s*(\d+)", text): z.setdefault(c, {}).setdefault(feld, int(v))
    if not z or set(z) != set(namen) or any(len(x) != 5 for x in z.values()): return []
    if sum(x["win"] - x["loss"] for x in z.values()) or sum(x["draw"] for x in z.values()) % 2: return []
    return [[namen[c][1], x["win"] + x["draw"] + x["loss"], x["win"], x["draw"], x["loss"], x["gf"], x["ga"], 3 * x["win"] + x["draw"]] for c, x in z.items()]
assert tabelle("|win_A=2|draw_A=1|loss_A=0|gf_A=5|ga_A=1\n|win_Ö=0|draw_Ö=1|loss_Ö=2|gf_Ö=1|ga_Ö=5\n|adjust_points_A=-3", {"A": ("a", "a"), "Ö": ("ö", "ö")}) == [["a", 3, 2, 1, 0, 5, 1, 7], ["ö", 3, 0, 1, 2, 1, 5, 1]]
assert tabelle("|win_A=2|draw_A=1|loss_A=0|gf_A=5|ga_A=1", {"A": ("a", "a"), "B": ("b", "b")}) == []

def saisonstand_bauen():
    q = json.loads(ZIEL.read_text())
    zu = q["vereine"]
    plan = json.loads(PLAN.read_text()) if PLAN.exists() else {"ligen": []}
    def nr(name, land, stufe): return zu.get(f"{land}|{name}") or finden(name, land, stufe)
    ligen, tabellen, offen = [], [], []
    weltname = {v[0]: v[1] for v in vereine}
    for land, stufe, art in WIKI:
        text = artikel_text(art % jahr)
        namen = namen_der_tabelle(text)
        code = {c: nr(a, land, stufe) or nr(z, land, stufe) for c, (z, a) in namen.items()}
        offen += [f"{land} {stufe}: {namen[c][1]}" for c, n in code.items() if n is None]
        wiki = {z: weltname[n] for c, (_, z) in namen.items() if (n := code[c]) in weltname}
        # the world's own names: also CalcioM 2.0, which does not know every spelling of Wikipedia, finds these clubs
        for c, n in code.items():
            if n in weltname and list(code.values()).count(n) == 1: namen[c] = (namen[c][0], weltname[n])
        abzug = [[namen[c][1], int(v)] for c, v in re.findall(r"\|\s*adjust_points_([^\W_]+)\s*=\s*(-?\d+)", text) if c in namen and int(v) != 0]
        # a list of its own: older versions of CalcioM don't know it and read the rest as before
        if tab := tabelle(text, namen):
            tabellen.append({"land": land, "stufe": stufe, "artikel": art % jahr, "vereine": tab, "abzug": abzug})
            print(f"{art % jahr}: Tabelle, {sum(z[1] for z in tab) // 2} Spiele")
        if "match_" not in text: offen.append(f"{art % jahr}: keine Ergebnisse"); continue
        tage = {(h, a): tag for l in plan["ligen"] if l["land"] == land and l["stufe"] == stufe for tag, _, h, a in l["spiele"]}
        spiele = []
        for h, a, inhalt in re.findall(r"\|\s*match_([^\W_]+)_([^\W_]+)\s*=([^\n]*)", text):
            inhalt = inhalt.split("| match_")[0]
            m = re.search(r"(\d+)\s*[–-]\s*(\d+)", ohne_markup(inhalt))
            if not m or h not in namen or a not in namen: continue
            # clubs by name: the world CalcioM loads decides who they are (its numbers differ from the built-in world's)
            spiele.append([namen[h][1], namen[a][1], int(m.group(1)), int(m.group(2)), tage.get((code[h], code[a]))])
        def liste(titel): return [[wiki.get(v, v), n, z] for n, v, z in rangliste(text, titel)]
        ligen.append({"land": land, "stufe": stufe, "artikel": art % jahr, "stand": stand_von(text), "spiele": spiele, "abzug": abzug,
                      "torjaeger": liste("Top (?:goal)?scorers"), "vorlagen": liste("Top assists")})
        print(f"{art % jahr}: {len(spiele)} Spiele, {len(ligen[-1]['torjaeger'])} Torschützen, {len(ligen[-1]['vorlagen'])} Vorlagengeber, Stand {ligen[-1]['stand']}")
    pokale = []
    for land, art, titel in POKALE:
        runden, pstand = pokal(wikitext(titel % jahr), land)
        if not runden: offen.append(f"{titel % jahr}: keine Spiele"); continue
        pokale.append({"land": land, "art": art, "artikel": titel % jahr, "stand": pstand, "runden": runden})
        n = sum(1 for r in runden for x in r["spiele"] if x[4] is not None)
        print(f"{titel % jahr}: {len(runden)} Runden, {n} Ergebnisse, Stand {pstand}, ohne Weltverein {sum(1 for r in runden for x in r['spiele'] for k in (2, 3) if x[k] is None)}")
    # OpenLigaDB (ODbL): the leagues and cups CalcioM reads live, kept for a start without internet; only the fields it reads
    oldb = {}
    for k in [x["kuerzel"] for x in q["openligadb"]["ligen"] + q["openligadb"]["pokale"]]:
        try: oldb[k] = [schmal(x) for x in holen(f"{q['openligadb']['adresse']}/getmatchdata/{k}/{q['saison']}")]
        except Exception as e: offen.append(f"OpenLigaDB {k}: {e}"); continue
        print(f"OpenLigaDB {k}: {len(oldb[k])} Spiele")
    (PAKET.parent / "openligadb.json").write_text(json.dumps(oldb, ensure_ascii=False, separators=(",", ":")) + "\n")
    stand = max((l["stand"] for l in ligen if l["stand"]), default=None)
    PAKET.parent.mkdir(parents=True, exist_ok=True)
    PAKET.write_text(json.dumps({"saison": SAISON, "stand": stand, "quelle": "Wikipedia, CC BY-SA 4.0", "ligen": ligen, "tabellen": tabellen, "pokale": pokale}, ensure_ascii=False) + "\n")
    for o in offen: print("  offen:", o)

if __name__ == "__main__":
    quellen_bauen() if "--quellen" in sys.argv else saisonstand_bauen()
