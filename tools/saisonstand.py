#!/usr/bin/env python3
"""The real running season for CalcioM's live start, from free sources.

    python3 -I tools/saisonstand.py --quellen [world.json]   -> pakete/live-quellen/live/quellen.json
    python3 -I tools/saisonstand.py [world.json]             -> pakete/echte-saison-live/live/ergebnisse.json

--quellen: where the live start reads (addresses only, no data) and the lists that turn a source's club name into the
FL27 club number of CalcioM's world, matched against the world's clubs of the same country and tier; a name that is not
unambiguous is left out and printed.
Default: results, deductions, top scorers and assists of the Wikipedia leagues (CC BY-SA 4.0) with the world's club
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
# Sofascore unique tournament ids (only read with the "Extended" switch, locally)
SOFA = [(17, "England", 1), (18, "England", 2), (35, "Deutschland", 1), (44, "Deutschland", 2), (8, "Spanien", 1), (54, "Spanien", 2),
        (23, "Italien", 1), (53, "Italien", 2), (34, "Frankreich", 1), (182, "Frankreich", 2), (37, "Niederlande", 1), (238, "Portugal", 1),
        (38, "Belgien", 1), (36, "Schottland", 1), (52, "Türkei", 1), (45, "Österreich", 1), (215, "Schweiz", 1), (39, "Dänemark", 1),
        (185, "Griechenland", 1), (242, "USA", 1), (325, "Brasilien", 1), (155, "Argentinien", 1), (955, "Saudi-Arabien", 1), (196, "Japan", 1)]
# names the matching cannot settle (source name -> world name)
FEST = {"FC Arsenal": "Arsenal FC", "FC Liverpool": "Liverpool FC", "Sunderland": "Sunderland AFC", "1. FC Köln": "FC Köln",
        "Athletic Bilbao": "Athletic Club", "Inter Milan": "Inter", "AC Milan": "Milan",
        "Brest": "Stade Brestois", "Lyon": "Olympique Lyonnais", "Rennes": "Stade Rennais FC", "Celta B": "RC Celta Fortuna",
        "Laval": "Stade Lavallois", "Royal Charleroi SC": "RSC Charleroi", "Club Brugge": "Club Brugge KV", "Amedspor": "Amed SK",
        "Kasımpaşa": "Kasimpaşa SK", "Kasımpaşa S.K.": "Kasimpaşa SK", "Austria Wien": "FK Austria Vienna", "FK Austria Wien": "FK Austria Vienna"}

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

def finden(name, land, stufe):
    """The world's club number for a source name: same tier first, then the country; unique or None."""
    if name in FEST:
        hit = [v[0] for v in vereine if v[1] == FEST[name]]
        if len(hit) == 1: return hit[0]
    k = kern(name)
    if not k: return None
    for kreis in ([v for v in vereine if v[2] == land and v[3] == stufe], [v for v in vereine if v[2] == land]):
        for test in (lambda kk: kk == k, lambda kk: kk <= k or k <= kk, lambda kk: len(kk & k) >= 1):
            hit = {v[0] for v in kreis if kern(v[1]) and test(kern(v[1]))}
            if len(hit) == 1: return hit.pop()
            if len(hit) > 1: break
    return None

def artikel_text(titel):
    """The season article and, where it only calls one, its table template."""
    t = wikitext(titel)
    if "#invoke:Sports table" in t and "name_" in t: return t
    m = re.search(r"\{\{(\d{4}–\d{2}[^|}]*?table)", t)
    return t + "\n" + wikitext("Template:" + m.group(1)) if m else t

def namen_der_tabelle(text):
    """code -> (link target, shown name) of a Sports table."""
    return {c: (z.strip(), (a or z).strip()) for c, z, a in re.findall(r"\|\s*name_([A-Za-z0-9]+)\s*=\s*\[\[([^|\]]+)(?:\|([^\]]+))?\]\]", text)}

jahr = f"{SAISON}–{(SAISON + 1) % 100:02d}"

def quellen_bauen():
    zuordnung, offen = {}, []
    def merken(name, land, stufe):
        nr = finden(name, land, stufe)
        if nr is None: offen.append(f"{land} {stufe}: {name}")
        else: zuordnung[f"{land}|{name}"] = nr
    for kurz, land, stufe in OLDB:
        for t in holen(f"https://api.openligadb.de/getavailableteams/{kurz}/{SAISON}"): merken(t["teamName"], land, stufe)
    for land, stufe, art in WIKI:
        for ziel, anzeige in namen_der_tabelle(artikel_text(art % jahr)).values():
            merken(anzeige, land, stufe); merken(ziel, land, stufe)
    quellen = {
        "saison": SAISON,
        "openligadb": {"adresse": "https://api.openligadb.de", "lizenz": "OpenLigaDB, ODbL 1.0", "ligen": [{"kuerzel": k, "land": l, "stufe": s} for k, l, s in OLDB]},
        "wikipedia": {"lizenz": "Wikipedia, CC BY-SA 4.0", "ligen": [{"land": l, "stufe": s, "artikel": a % jahr} for l, s, a in WIKI]},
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

def saisonstand_bauen():
    q = json.loads(ZIEL.read_text())
    zu = q["vereine"]
    plan = json.loads(PLAN.read_text()) if PLAN.exists() else {"ligen": []}
    def nr(name, land, stufe): return zu.get(f"{land}|{name}") or finden(name, land, stufe)
    ligen, offen = [], []
    for land, stufe, art in WIKI:
        text = artikel_text(art % jahr)
        if "match_" not in text: offen.append(f"{art % jahr}: keine Ergebnisse"); continue
        namen = namen_der_tabelle(text)
        code = {c: nr(a, land, stufe) or nr(z, land, stufe) for c, (z, a) in namen.items()}
        offen += [f"{land} {stufe}: {namen[c][1]}" for c, n in code.items() if n is None]
        tage = {(h, a): tag for l in plan["ligen"] if l["land"] == land and l["stufe"] == stufe for tag, _, h, a in l["spiele"]}
        spiele = []
        for h, a, inhalt in re.findall(r"\|\s*match_([A-Za-z0-9]+)_([A-Za-z0-9]+)\s*=([^\n]*)", text):
            inhalt = inhalt.split("| match_")[0]
            m = re.search(r"(\d+)\s*[–-]\s*(\d+)", ohne_markup(inhalt))
            if not m or code.get(h) is None or code.get(a) is None: continue
            spiele.append([code[h], code[a], int(m.group(1)), int(m.group(2)), tage.get((code[h], code[a]))])
        abzug = [[code[c], int(v)] for c, v in re.findall(r"\|\s*adjust_points_([A-Za-z0-9]+)\s*=\s*(-?\d+)", text) if code.get(c) is not None and int(v) != 0]
        def liste(titel): return [[nr(v, land, stufe), n, z] for n, v, z in rangliste(text, titel) if nr(v, land, stufe) is not None]
        ligen.append({"land": land, "stufe": stufe, "artikel": art % jahr, "stand": stand_von(text), "spiele": spiele, "abzug": abzug,
                      "torjaeger": liste("Top (?:goal)?scorers"), "vorlagen": liste("Top assists")})
        print(f"{art % jahr}: {len(spiele)} Spiele, {len(ligen[-1]['torjaeger'])} Torschützen, {len(ligen[-1]['vorlagen'])} Vorlagengeber, Stand {ligen[-1]['stand']}")
    stand = max((l["stand"] for l in ligen if l["stand"]), default=None)
    PAKET.parent.mkdir(parents=True, exist_ok=True)
    PAKET.write_text(json.dumps({"saison": SAISON, "stand": stand, "quelle": "Wikipedia, CC BY-SA 4.0", "ligen": ligen}, ensure_ascii=False) + "\n")
    for o in offen: print("  offen:", o)

if __name__ == "__main__":
    quellen_bauen() if "--quellen" in sys.argv else saisonstand_bauen()
