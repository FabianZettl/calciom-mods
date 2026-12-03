"""Builds pakete/echte-laufbahnen/realdaten/laufbahnen.json: real club careers (seasons up to and including 2025-26)
of the players in CalcioM's FL27 world, from Wikidata (CC0, finding the player) and the English Wikipedia (CC BY-SA,
the "Career statistics" table, else the infobox).

    python3 -I tools/laufbahnen.py <cache folder>

Polite: about one request per second, descriptive User-Agent, backs off on 429/maxlag. Rerunnable: Wikidata answers
are cached in <cache>/wd/, parsed Wikipedia results in <cache>/wp.jsonl (raw articles are not kept)."""
import csv, hashlib, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

HOME = Path.home()
WELT = HOME / "Projects/calciom/calciom/assets/world.json"
SOFIFA = HOME / ".local/share/calciom/sofifa/sofifa-alle-2026-11-24.csv"
ZIEL = Path(__file__).resolve().parent.parent / "pakete/echte-laufbahnen/realdaten/laufbahnen.json"
UA = "CalcioM-Laufbahnen/1.0 (football manager data pack builder; ~1 req/s)"
LETZTE_SAISON = 2025  # start year of the last real season (2025-26); CalcioM's own seasons begin with 2026-27

CACHE = Path(sys.argv[1] if len(sys.argv) > 1 else "cache"); (CACHE / "wd").mkdir(parents=True, exist_ok=True)
_letzt = [0.0]

def holen(url, data=None, cache=True):
    k = CACHE / "wd" / (hashlib.sha1((url + (data or "")).encode()).hexdigest() + ".json")
    if cache and k.exists(): return json.loads(k.read_text())
    for versuch in range(6):
        time.sleep(max(0, 1.05 - (time.time() - _letzt[0])))
        _letzt[0] = time.time()
        req = urllib.request.Request(url, data=data.encode() if data else None, headers={
            "User-Agent": UA, "Accept": "application/sparql-results+json, application/json",
            **({"Content-Type": "application/x-www-form-urlencoded"} if data else {})})
        try:
            with urllib.request.urlopen(req, timeout=120) as r: j = json.loads(r.read())
            if isinstance(j, dict) and "error" in j: raise RuntimeError(j["error"].get("code"))  # maxlag, too busy: never cache
            if cache: k.write_text(json.dumps(j))
            return j
        except Exception as e:
            print("  warte nach Fehler:", e, file=sys.stderr, flush=True); time.sleep(15 * (versuch + 1))
    raise RuntimeError("gave up: " + url[:120])

def sparql(q): return holen("https://query.wikidata.org/sparql", urllib.parse.urlencode(dict(query=q, format="json")))["results"]["bindings"]
def v(b, k): return b[k]["value"] if k in b else None
def qid(u): return u.rsplit("/", 1)[-1] if u else None

# ------------------------------------------------------------------ names and clubs
FUELL = {"fc", "cf", "afc", "sc", "ac", "as", "ss", "us", "cd", "ud", "sd", "rc", "club", "de", "the", "football", "futbol", "calcio",
         "f", "c", "a", "s", "if", "fk", "sk", "bk", "cp", "ec", "se", "sv", "vfl", "vfb", "tsg", "1", "the"}
def toks(s): return [t for t in re.sub(r"[^a-z0-9 ]+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).split()]
def kern(s): return frozenset(t for t in toks(s) if t not in FUELL)

w = json.load(open(WELT))
spieler, weltvereine = [], [t["name"] for t in w["teams"]]
for t in w["teams"]:
    l = t.get("league", -1)
    if l is None or not 0 <= l < len(w["leagues"]): continue
    for pid, name, pos, age, ovr, no in t["squad"]:
        spieler.append(dict(id=pid, name=name, alter=age, verein=t["name"]))
vk = [(kern(n), n) for n in weltvereine if kern(n)]
def weltname(quelle):
    """The world's club name for a source club name when it is unambiguous, else the source name."""
    k = kern(quelle)
    if not k: return quelle
    gleich = {n for kk, n in vk if kk == k}
    if len(gleich) == 1: return gleich.pop()
    teil = {n for kk, n in vk if k <= kk}
    return teil.pop() if len(teil) == 1 else quelle
def gleicher_verein(a, b):
    ka, kb = kern(a), kern(b)
    return bool(ka and kb and (ka <= kb or kb <= ka))

# SoFIFA: full name and birth year (surname + age ±1 + club)
idx = {}
for r in csv.DictReader(open(SOFIFA, encoding="utf-8-sig"), delimiter=";"):
    for n in (r["Name"], r["Vollständiger Name"]):
        t = toks(n)
        if t: idx.setdefault(t[-1], []).append(r)
for p in spieler:
    n = toks(p["name"])
    best, bs = None, 0
    for r in idx.get(n[-1] if n else "", []):
        if not r["Alter"].isdigit() or abs(int(r["Alter"]) - p["alter"]) > 1: continue
        s = 1 + (3 if n in (toks(r["Name"]), toks(r["Vollständiger Name"])) else 0) + (2 if gleicher_verein(p["verein"], r["Verein"]) else 0)
        if s > bs: best, bs = r, s
    if best and bs >= 3:
        p["voll"] = best["Vollständiger Name"]
        if best["Geburtsjahr"].isdigit(): p["geb"] = int(best["Geburtsjahr"])
print("Welt:", len(spieler), "Spieler, SoFIFA-Geburtsjahr bei", sum("geb" in p for p in spieler), flush=True)

# ------------------------------------------------------------------ 1. Wikidata: candidates by exact label/alias
SPRACHEN = ["en", "mul", "de", "es", "fr", "it", "pt", "nl", "tr"]
def namen(p): return list(dict.fromkeys(x for x in (p["name"], p.get("voll")) if x))
kand = {}  # qid -> dict(geb=set, wp=title)
for s in range(0, len(spieler), 40):
    teil = spieler[s:s + 40]
    werte = " ".join(json.dumps(n, ensure_ascii=False) + "@" + l for p in teil for n in namen(p) for l in SPRACHEN)
    gef = {}
    for b in sparql(f"""SELECT DISTINCT ?name ?p ?geb ?wp WHERE {{ VALUES ?name {{ {werte} }}
      ?p rdfs:label|skos:altLabel ?name. ?p wdt:P106 wd:Q937857.
      OPTIONAL {{ ?p wdt:P569 ?geb }} OPTIONAL {{ ?wp schema:about ?p; schema:isPartOf <https://en.wikipedia.org/> }} }}"""):
        q = qid(v(b, "p")); gef.setdefault(v(b, "name"), set()).add(q)
        k = kand.setdefault(q, dict(geb=set(), wp=None))
        if v(b, "geb") and v(b, "geb")[:4].isdigit(): k["geb"].add(int(v(b, "geb")[:4]))
        if v(b, "wp"): k["wp"] = urllib.parse.unquote(v(b, "wp").rsplit("/wiki/", 1)[1]).replace("_", " ")
    for p in teil: p["kand"] = sorted({q for n in namen(p) for q in gef.get(n, ())})
    if s % 2000 == 0: print("Wikidata", s, "/", len(spieler), flush=True)

# clubs of candidates that need the club to decide (namesakes, or birth year only ±1)
def jahre(p): return ({p["geb"]} if "geb" in p else {2025 - p["alter"], 2026 - p["alter"]})
def nah(p): j = jahre(p); return {min(j) - 1, max(j) + 1}
brauchen = sorted({q for p in spieler for q in p["kand"]
                   if len([x for x in p["kand"] if kand[x]["geb"] & jahre(p)]) != 1})
vereine_von = {}
for s in range(0, len(brauchen), 150):
    werte = " ".join("wd:" + q for q in brauchen[s:s + 150])
    for b in sparql(f"""SELECT ?p ?l WHERE {{ VALUES ?p {{ {werte} }} ?p wdt:P54 ?t. ?t rdfs:label ?l FILTER(lang(?l)="en") }}"""):
        vereine_von.setdefault(qid(v(b, "p")), []).append(v(b, "l"))

stat = dict(sicher=0, verein=0, doppelt=0, ohne=0)
for p in spieler:
    sicher = [q for q in p["kand"] if kand[q]["geb"] & jahre(p)]
    am_verein = lambda qs: [q for q in qs if any(gleicher_verein(p["verein"], l) for l in vereine_von.get(q, []))]
    p["qid"] = None
    if len(sicher) == 1: p["qid"] = sicher[0]; stat["sicher"] += 1
    elif len(sicher) > 1:
        v1 = am_verein(sicher)
        if len(v1) == 1: p["qid"] = v1[0]; stat["verein"] += 1
        else: stat["doppelt"] += 1  # namesakes with the same birth year: dropped, not guessed
    else:
        v1 = am_verein([q for q in p["kand"] if kand[q]["geb"] & nah(p)])
        if len(v1) == 1: p["qid"] = v1[0]; stat["verein"] += 1
        else: stat["ohne"] += 1
gefunden = [p for p in spieler if p["qid"]]
# one Wikidata item for two world players (duplicates in the world): drop both
zahl = {}
for p in gefunden: zahl[p["qid"]] = zahl.get(p["qid"], 0) + 1
for p in gefunden:
    if zahl[p["qid"]] > 1: p["qid"] = None; stat["doppelt"] += 1
gefunden = [p for p in spieler if p["qid"]]
print("Wikidata:", stat, "gefunden", len(gefunden), flush=True)

# ------------------------------------------------------------------ 2. Wikipedia: parse each article once
def ohne_vorlagen(t):
    """Removes refs, comments and templates (nested), keeps link texts."""
    t = re.sub(r"<!--.*?-->|<ref[^>/]*/>|<ref[^>]*>.*?</ref>", "", t, flags=re.S)
    for _ in range(4): t = re.sub(r"\{\{(?:nowrap|nobr|small|sort|sortname)\|([^{}]*)\}\}", lambda m: m.group(1).split("|")[-1] if "sort" in m.group(0)[:8].lower() else m.group(1), t, flags=re.I)
    for _ in range(6): t = re.sub(r"\{\{[^{}]*\}\}", "", t)
    t = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", t)
    return t

def tabelle(text):
    """Grid of the first wikitable in text: list of rows, each a list of (is_header, cell text)."""
    i = text.find("{|")
    if i < 0: return []
    j = text.find("\n|}", i)
    zeilen, gitter, offen = re.split(r"\n\|-[^\n]*", text[i:j if j > 0 else None]), [], {}
    for z in zeilen[1:] if zeilen and zeilen[0].lstrip().startswith("{|") and "\n!" not in zeilen[0] and "\n|" not in zeilen[0] else zeilen:
        zellen = []
        for line in z.split("\n"):
            line = line.strip()
            if not line or line[0] not in "|!" or line.startswith("|+") or line.startswith("{|"): continue
            kopf = line[0] == "!"
            for c in re.split(r"\|\||!!", line[1:]):
                attr, _, inhalt = c.partition("|") if "|" in c and "=" in c.partition("|")[0] else ("", "", c)
                rs = re.search(r"rowspan\s*=\s*\"?(\d+)", attr); cs = re.search(r"colspan\s*=\s*\"?(\d+)", attr)
                zellen.append((kopf, inhalt.strip(), int(rs.group(1)) if rs else 1, int(cs.group(1)) if cs else 1))
        if not zellen: continue
        reihe, k = [], 0
        for kopf, inhalt, rs, cs in zellen:
            while k in offen:
                reihe.append(offen[k][0]); offen[k][1] -= 1
                if offen[k][1] == 0: del offen[k]
                k += 1
            for _ in range(cs):
                reihe.append((kopf, inhalt))
                if rs > 1: offen[k] = [(kopf, inhalt), rs - 1]
                k += 1
        while k in offen:
            reihe.append(offen[k][0]); offen[k][1] -= 1
            if offen[k][1] == 0: del offen[k]
            k += 1
        gitter.append(reihe)
    return gitter

SAISON = re.compile(r"^(\d{4})(?:\s*[–\-/]\s*(\d{2,4}))?$")
def saison(s):
    m = SAISON.match(s.strip())
    if not m: return None
    a = int(m.group(1)); b = m.group(2)
    e = a if not b else (int(b) if len(b) == 4 else a // 100 * 100 + int(b) + (100 if int(b) < a % 100 else 0))
    return (a, e) if 1950 < a < 2040 and 0 <= e - a <= 1 else None
def zahl(s):
    s = s.strip()
    if s in ("—", "–", "-", ""): return 0
    m = re.match(r"\d+", s); return int(m.group()) if m else None

def vereinstabelle(text):
    """Stations from the club table of "Career statistics": [(club, von, bis, offen, apps, goals, assists, art, loan)]."""
    m = re.search(r"\n==\s*(?:Career statistics|Statistics|Career stats)\s*==", text, re.I)
    if not m: return None
    teil = text[m.end():]
    n = re.search(r"\n==[^=]", teil); teil = teil[:n.start()] if n else teil
    g = tabelle(ohne_vorlagen(teil))
    if len(g) < 3: return None
    kopf = [r for r in g[:3] if all(h for h, _ in r)]
    if not kopf: return None
    breite = max(len(r) for r in g)
    label = [" ".join(r[c][1] for r in kopf if c < len(r)).lower() for c in range(breite)]
    def spalte(*worte, letzte=False):
        cs = [c for c, l in enumerate(label) if all(x in l for x in worte)]
        return (cs[-1] if letzte else cs[0]) if cs else None
    c_saison, c_verein = spalte("season"), spalte("club") if spalte("club") is not None else spalte("team")
    c_tot_a, c_tot_g = spalte("total", "app", letzte=True), spalte("total", "goal", letzte=True)
    art = "alle" if c_tot_a is not None and c_tot_g is not None else "liga"
    c_a, c_g = (c_tot_a, c_tot_g) if art == "alle" else (spalte("league", "app"), spalte("league", "goal"))
    c_v = spalte("total", "assist", letzte=True) if art == "alle" else spalte("league", "assist")
    if None in (c_saison, c_verein, c_a, c_g): return None
    zeilen = []
    for r in g[len(kopf):]:
        if len(r) <= max(c_saison, c_verein, c_a, c_g): continue
        s = saison(r[c_saison][1])
        if not s or r[c_saison][0]: continue
        verein = r[c_verein][1].strip()
        leihe = bool(re.search(r"\(\s*loan\s*\)|→", verein, re.I))
        verein = re.sub(r"\(\s*loan\s*\)|→", "", verein, flags=re.I).strip(" ,")
        zeilen.append((verein, s, zahl(r[c_a][1]), zahl(r[c_g][1]), zahl(r[c_v][1]) if c_v is not None and c_v < len(r) else None, leihe))
    if not zeilen: return None
    st = []
    for verein, (a, e), sp, to, vo, leihe in zeilen:
        nach = a > LETZTE_SAISON  # a season after 2025-26: only tells that the station goes on
        if st and st[-1]["v"] == verein and st[-1]["bis"] in (a, a + 1, e) and not st[-1]["_zu"]:
            x = st[-1]
            if nach: x["offen"] = True; x["_zu"] = True; continue
            x["bis"] = e
            for k, val in (("spiele", sp), ("tore", to), ("vorlagen", vo)):
                x[k] = None if x[k] is None or val is None else x[k] + val
            x["leihe"] = x["leihe"] or leihe
        elif not nach:
            st.append(dict(v=verein, von=a, bis=e, offen=False, spiele=sp, tore=to, vorlagen=vo, leihe=leihe, art=art, _zu=False))
        elif st and st[-1]["v"] == verein: st[-1]["offen"] = True
    for x in st: x.pop("_zu")
    return st

def infobox(text):
    i = text.find("{{Infobox football biography")
    if i < 0: return None
    tiefe, k = 0, i
    while k < len(text):
        if text.startswith("{{", k): tiefe += 1; k += 2
        elif text.startswith("}}", k):
            tiefe -= 1; k += 2
            if tiefe == 0: break
        else: k += 1
    f = {}
    for m in re.finditer(r"\|\s*([\w\-]+)\s*=\s*(.*?)(?=\n\s*\||\n?\}\}$)", text[i:k], re.S):
        f[m.group(1).strip().replace("_", "").replace("-", "")] = m.group(2).strip()
    return f

def aus_infobox(f):
    """Fallback stations from the infobox: an open current station (it runs until today) gets no numbers."""
    st = []
    for n in range(1, 40):
        roh = f.get(f"clubs{n}")
        if not roh: continue
        verein = ohne_vorlagen(roh).strip()
        if not verein: continue
        leihe = bool(re.search(r"\(\s*loan\s*\)|→", verein, re.I))
        verein = re.sub(r"\(\s*loan\s*\)|→", "", verein, flags=re.I).strip(" ,")
        j = re.findall(r"\d{4}", ohne_vorlagen(f.get(f"years{n}", "")))
        if not j: continue
        von, bis = int(j[0]), int(j[1]) if len(j) > 1 else None
        offen = bis is None and bool(re.search(r"[–\-]\s*$", ohne_vorlagen(f.get(f"years{n}", "")).strip()))
        if von > LETZTE_SAISON: continue  # joined after 2025-26
        if bis is None and not offen: bis = von
        zahlen = not offen and bis <= LETZTE_SAISON + 1
        sp, to = (zahl(ohne_vorlagen(f.get(f"caps{n}", ""))), zahl(ohne_vorlagen(f.get(f"goals{n}", "")))) if zahlen else (None, None)
        if zahlen and not ohne_vorlagen(f.get(f"caps{n}", "")).strip(): sp = to = None
        st.append(dict(v=verein, von=von, bis=min(bis, LETZTE_SAISON + 1) if bis else None, offen=offen, spiele=sp, tore=to, vorlagen=None, leihe=leihe, art="liga"))
    return st

def laenderspiele(text, f):
    """Senior national team caps up to the end of 2025 from the year table of "International" (the infobox runs until today)."""
    m = re.search(r"\n===?\s*International\s*===?", text)
    if not m: return None
    teil = text[m.end():]
    n = re.search(r"\n==?[^=]", teil); teil = teil[:n.start()] if n else teil
    g = tabelle(ohne_vorlagen(teil))
    if not g: return None
    sp = to = 0; gefunden = False
    for r in g:
        werte = [c for h, c in r]
        jahr = next((int(x) for x in werte if re.fullmatch(r"\d{4}", x.strip() or "")), None)
        team = " ".join(werte[:1])
        if jahr is None or re.search(r"\bU-?\d\d|under|olympic|\bB\b", team, re.I): continue
        z = [zahl(x) for x in werte[werte.index(str(jahr)) + 1:] if zahl(x) is not None] if str(jahr) in werte else []
        if len(z) < 2 or jahr > LETZTE_SAISON: continue
        sp += z[0]; to += z[1]; gefunden = True
    return dict(spiele=sp, tore=to, bis=LETZTE_SAISON) if gefunden else None

def auswerten(text):
    f = infobox(text) or {}
    st = vereinstabelle(text)
    quelle = "tabelle"
    ib = aus_infobox(f)
    if not st:
        st, quelle = ib, "infobox"
    else:
        # many tables start late: earlier closed infobox stations at clubs the table does not have go in front
        erste, in_tab = min(x["von"] for x in st), [kern(x["v"]) for x in st]
        vorne = [x for x in ib if x["bis"] is not None and x["bis"] <= erste and not any(kern(x["v"]) & k for k in in_tab)]
        st = vorne + st
        # a table updated before 2026-27 started: the club is still open when the infobox says so
        offen = [x for x in ib if x["offen"]]
        if offen and kern(offen[-1]["v"]) == kern(st[-1]["v"]): st[-1]["offen"] = True
    # loans the table did not mark: the infobox knows them
    leihen = {(kern(ohne_vorlagen(f.get(f"clubs{n}", ""))), n) for n in range(1, 40) if re.search(r"\(\s*loan\s*\)|→", f.get(f"clubs{n}", ""), re.I)}
    for x in st:
        if not x["leihe"] and any(k and k == kern(x["v"]) for k, _ in leihen): x["leihe"] = True
    return st, quelle, laenderspiele(text, f)

WP = CACHE / "wp.jsonl"
fertig = {}
if WP.exists():
    for z in WP.read_text().splitlines():
        if z.strip(): e = json.loads(z); fertig[e["titel"]] = e
titel = sorted({kand[p["qid"]]["wp"] for p in gefunden if kand[p["qid"]]["wp"]} - set(fertig))
print("Wikipedia: zu holen", len(titel), "schon da", len(fertig), flush=True)
with open(WP, "a") as aus:
    for s in range(0, len(titel), 50):
        ts = titel[s:s + 50]
        q = urllib.parse.urlencode(dict(action="query", prop="revisions", rvprop="content|ids", rvslots="main", format="json",
                                        formatversion=2, redirects=1, maxlag=5, titles="|".join(ts)))
        j = holen("https://en.wikipedia.org/w/api.php?" + q, cache=False)["query"]
        um = {r["from"]: r["to"] for r in j.get("normalized", []) + j.get("redirects", [])}
        seiten = {pg["title"]: pg for pg in j["pages"] if "revisions" in pg}
        for t in ts:
            ziel = um.get(um.get(t, t), um.get(t, t)); pg = seiten.get(ziel)
            e = dict(titel=t, rev=None, st=[], quelle=None, land=None)
            if pg:
                rv = pg["revisions"][0]
                try: e["st"], e["quelle"], e["land"] = auswerten(rv["slots"]["main"]["content"])
                except Exception as ex: e["fehler"] = str(ex)[:200]
                e["rev"], e["seite"] = rv["revid"], pg["title"]
            fertig[t] = e; aus.write(json.dumps(e, ensure_ascii=False) + "\n")
        aus.flush()
        if s % 1000 == 0: print("Wikipedia", s, "/", len(titel), flush=True)

# ------------------------------------------------------------------ 3. write the pack file
def zusammen(st):
    """Follow-on seasons at the same club are one station (calendar-year leagues give one table row per year)."""
    aus = []
    for x in st:
        y = aus[-1] if aus else None
        if y and y["v"] == x["v"] and y["leihe"] == x["leihe"] and not y["offen"] and y["bis"] is not None and x["von"] <= y["bis"] + 1:
            y["bis"], y["offen"] = x["bis"], x["offen"]
            for k in ("spiele", "tore", "vorlagen"):
                y[k] = None if y[k] is None or x[k] is None else y[k] + x[k]
            if y["art"] != x["art"]: y["art"] = "liga"
        else: aus.append(dict(x))
    return aus
assert [x["bis"] for x in zusammen([dict(v="A", von=2023, bis=2023, offen=False, spiele=1, tore=0, vorlagen=None, leihe=False, art="alle"),
    dict(v="A", von=2024, bis=2024, offen=False, spiele=2, tore=1, vorlagen=None, leihe=False, art="alle"),
    dict(v="B", von=2025, bis=None, offen=True, spiele=None, tore=None, vorlagen=None, leihe=False, art="liga")])] == [2024, None]

def sauber(x):
    d = dict(v=weltname(x["v"]), von=x["von"])
    if x["bis"] is not None and not x["offen"]: d["bis"] = x["bis"]
    for k in ("spiele", "tore", "vorlagen"):
        if x[k] is not None: d[k] = x[k]
    if x["leihe"]: d["leihe"] = True
    if x["spiele"] is not None: d["art"] = x["art"]
    return d
aus, z = {}, dict(tabelle=0, infobox=0, ohne_artikel=0, leer=0)
for p in gefunden:
    t = kand[p["qid"]]["wp"]
    e = fertig.get(t) if t else None
    if not e: z["ohne_artikel"] += 1; continue
    if not any(x["v"] for x in e["st"]): z["leer"] += 1; continue
    z[e["quelle"]] += 1
    eintrag = dict(stationen=[sauber(x) for x in zusammen(e["st"]) if x["v"] and (x["bis"] is None or x["bis"] >= x["von"])], quelle=f"{e.get('seite', t)}#{e['rev']}")
    if e.get("land"): eintrag["land"] = e["land"]
    aus[str(p["id"])] = eintrag
ZIEL.parent.mkdir(parents=True, exist_ok=True)
stand = time.strftime("%Y-%m-%d")
ZIEL.write_text(json.dumps(dict(stand="Saisonende 2025/26", abruf=stand,
    quelle="Englische Wikipedia (Career statistics, sonst Infobox; CC BY-SA 4.0) und Wikidata (CC0)", spieler=aus),
    ensure_ascii=False, separators=(",", ":")))
st_alle = [s for e in aus.values() for s in e["stationen"]]
bericht = dict(welt=len(spieler), wikidata=len(gefunden), wikidata_stat=stat, artikel=sum(1 for p in gefunden if kand[p["qid"]]["wp"]),
               im_paket=len(aus), quelle=z, stationen=len(st_alle), mit_spielen=sum("spiele" in s for s in st_alle),
               alle_wettbewerbe=sum(s.get("art") == "alle" for s in st_alle), leihen=sum(bool(s.get("leihe")) for s in st_alle),
               mit_vorlagen=sum("vorlagen" in s for s in st_alle), bis_2026=sum(any(s.get("bis") == 2026 or "bis" not in s for s in e["stationen"]) for e in aus.values()),
               laenderspiele=sum("land" in e for e in aus.values()), weltname=sum(s["v"] in set(weltvereine) for s in st_alle), groesse=ZIEL.stat().st_size)
(CACHE / "bericht.json").write_text(json.dumps(bericht, ensure_ascii=False, indent=1))
print(json.dumps(bericht, ensure_ascii=False, indent=1))
