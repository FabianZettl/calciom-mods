#!/usr/bin/env python3
"""Builds pakete/stadien/stadien.json: the layout of each club's real stadium (round or square, running track, which
sides have a stand, name and rough size of each stand, closed corners) from OpenStreetMap (© OpenStreetMap
contributors, ODbL 1.0). Clubs, stadium names, cities and capacities come from pakete/echte-vereinsfuehrung.

    python3 -I tools/stadien_osm.py <cache folder> [holen|auswerten|beides] [<league> ...]

Polite: Nominatim about one request per second, Overpass one request after another with pauses, retries on
429/502/504, every answer cached on disk (a rerun only fetches what is missing). Unsure matches are marked, never
guessed: `treffer` = sicher (the found name fits the stadium name), unsicher (only a stadium in the city, or another
name), fehlt (nothing found, the club gets CalcioM's default stadium)."""
import json, math, re, sys, time, tomllib, unicodedata, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VF = ROOT / "pakete/echte-vereinsfuehrung/vereinsfuehrung.toml"
ZIEL = ROOT / "pakete/stadien/stadien.json"
UA = "CalcioM-Stadien/1.0 (football manager data pack builder; one request at a time)"
OVERPASS = "https://overpass-api.de/api/interpreter"
OSM_API = "https://api.openstreetmap.org/api/0.6/map?bbox="
CACHE = Path(sys.argv[1] if len(sys.argv) > 1 else "cache")
MODUS = sys.argv[2] if len(sys.argv) > 2 else "beides"
LIGEN = sys.argv[3:]
_letzt = [0.0]


def holen(url, data=None, pause=1.1, versuche=7, roh=False):
    for versuch in range(versuche):
        u = url
        time.sleep(max(0, pause - (time.time() - _letzt[0])))
        _letzt[0] = time.time()
        req = urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data else None, headers={"User-Agent": UA})
        try:
            b = urllib.request.urlopen(req, timeout=180).read()
            return b if roh else json.loads(b)
        except Exception as e:  # 429/502/504 and timeouts: wait longer each time
            print("  Fehler", e, file=sys.stderr)
            if versuch + 1 < versuche: time.sleep(15 * (versuch + 1))
    return None


def cached(name, f):
    p = CACHE / name
    if p.exists(): return json.loads(p.read_text())
    if MODUS == "auswerten": return None
    v = f()
    if v is not None:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(v))
    return v


def schluessel(s): return re.sub(r"[^a-z0-9]+", "_", flach(s)).strip("_")
def flach(s): return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
FUELL = {"stadium", "stadion", "stadio", "estadio", "estadi", "stade", "arena", "park", "the", "de", "del", "la", "le", "di",
         "der", "an", "am", "im", "fc", "municipal", "comunale", "football", "ground", "olimpico"}
def woerter(s): return {w for w in re.findall(r"[a-z0-9]+", flach(s)) if len(w) > 2 and w not in FUELL}


# where the club data's stadium name does not find the ground on the map: the name and town OpenStreetMap knows it by
SUCHE = {"Real Madrid": "Estadio Santiago Bernabéu, Madrid", "Barcelona": "Spotify Camp Nou, Barcelona",
         "Lille": "Stade Pierre-Mauroy, Villeneuve-d'Ascq", "Rennes": "Roazhon Park, Rennes", "Auxerre": "Stade de l'Abbé-Deschamps, Auxerre",
         "Troyes": "Stade de l'Aube, Troyes", "Feyenoord": "Stadion Feijenoord, Rotterdam", "Burnley FC": "Turf Moor, Burnley",
         "Watford FC": "Vicarage Road Stadium, Watford", "Lincoln City": "Sincil Bank, Lincoln", "Motherwell FC": "Fir Park, Motherwell",
         "Beşiktaş": "Tüpraş Stadyumu, İstanbul", "Internacional": "Estádio Beira-Rio, Porto Alegre", "Santos": "Vila Belmiro, Santos",
         "VfL Osnabrück": "Stadion an der Bremer Brücke, Osnabrück", "Energie Cottbus": "Stadion der Freundschaft, Cottbus",
         "Brøndby IF": "Brøndby Stadion, Brøndby", "Sporting Gijón": "El Molinón, Gijón", "SD Eibar": "Ipurua, Eibar",
         "Cádiz CF": "Estadio Nuevo Mirandilla, Cádiz", "UD Almería": "Estadio de los Juegos Mediterráneos, Almería",
         "River Plate": "Estadio Monumental, Buenos Aires", "Shakhtar Donetsk": "Arena Lviv, Lviv", "Al-Hilal": "Kingdom Arena, Riyadh"}

# oval or round grounds whose outline on the map stays below the limit of 0.95 (lowering it would make Old Trafford round)
RUND = {"relation/22227981",  # Allianz Arena
        "relation/4587734",   # Maracanã
        "relation/1646999",   # Monumental, Buenos Aires
        "way/71229178",       # Estádio da Luz
        "way/458731140",      # Metropolitano
        "way/3869991",        # MHPArena, Stuttgart
        "relation/2991844"}   # Olympic Stadium, Athens


def suchen(st, land="", club=""):
    """Nominatim: '<stadium>, <city>', '<stadium>', '<stadium>, <country>', then 'stadium <city>'. A hit is sure when its
    name shares a word with the stadium's name; a sports centre or pitch only counts with such a name. Returns (hit, sure)."""
    stadt = re.sub(r"\s*\(.*?\)", "", st.get("city") or "").strip()
    name = st["name"]
    versuche = [(f"{name}, {stadt}" if stadt else name, True), (name, True)]
    if club in SUCHE: versuche.insert(0, (SUCHE[club], True)); name = f"{name} {SUCHE[club].split(',')[0]}"
    if land: versuche.append((f"{name}, {land}", True))
    if stadt: versuche.append((f"stadium {stadt}", False))
    ersatz = None  # a stadium without a fitting name: kept as an unsure hit in case nothing better comes
    for q, gut in versuche:
        r = cached(f"nominatim/{schluessel(q)}.json", lambda: holen("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
            {"q": q, "format": "jsonv2", "limit": 10, "extratags": 1, "namedetails": 1})))
        for h in r or []:
            art = (h.get("category"), h.get("type"))
            namen = " ".join((h.get("namedetails") or {}).values()) + " " + h.get("name", "")
            passt = bool(woerter(name) & woerter(namen))
            stadion = art in (("leisure", "stadium"), ("building", "stadium"))
            if passt and (stadion or art in (("leisure", "sports_centre"), ("leisure", "pitch"))): return h, True
            if stadion and gut and not woerter(name): return h, True
            if stadion and ersatz is None: ersatz = h
    return ersatz, False


def umgebung(h):
    s, n, w, e = map(float, h["boundingbox"])
    m = 0.0008 if h.get("type") == "stadium" else 0.0015  # a pitch or a point: look further for the stands
    bb = f"{s - m},{w - m * 1.6},{n + m},{e + m * 1.6}"
    q = f"""[out:json][timeout:120];
(nwr["leisure"="stadium"]({bb}); way["building"]({bb}); relation["building"]({bb}); way["building:part"]({bb});
 nwr["leisure"~"^(track|pitch)$"]({bb}););
out geom;"""
    # Overpass first; when it is full (502/504 for long), the main API's map call for the small box, one at a time
    return cached(f"overpass/{h['osm_type']}_{h['osm_id']}.json", lambda: holen(OVERPASS, {"data": q}, pause=3, versuche=1) or karte(s - m, w - m * 1.6, n + m, e + m * 1.6))


def karte(s, w, n, e):
    """The OSM API's map of a small box, turned into Overpass 'out geom' elements (ways and relations with geometry)."""
    import xml.etree.ElementTree as ET
    b = holen(OSM_API + f"{w:.6f},{s:.6f},{e:.6f},{n:.6f}", pause=2, versuche=4, roh=True)
    if not b: return None
    x = ET.fromstring(b)
    knoten = {k.get("id"): {"lat": float(k.get("lat")), "lon": float(k.get("lon"))} for k in x.iter("node")}
    tags = lambda el: {t.get("k"): t.get("v") for t in el.findall("tag")}
    wege, els = {}, []
    for wy in x.iter("way"):
        g = [knoten[nd.get("ref")] for nd in wy.findall("nd") if nd.get("ref") in knoten]
        wege[wy.get("id")] = g
        if tags(wy): els.append({"type": "way", "id": int(wy.get("id")), "tags": tags(wy), "geometry": g})
    for r in x.iter("relation"):
        mem = [{"type": m.get("type"), "role": m.get("role"), "geometry": wege.get(m.get("ref"), [])} for m in r.findall("member") if m.get("type") == "way"]
        els.append({"type": "relation", "id": int(r.get("id")), "tags": tags(r), "members": mem})
    for k in x.iter("node"):
        if tags(k): els.append({"type": "node", "id": int(k.get("id")), "tags": tags(k), **knoten[k.get("id")]})
    return {"elements": els, "quelle": "api"}


# ---------------------------------------------------------------- geometry (local metres)
def dist(a, b): return math.hypot(a[0] - b[0], a[1] - b[1])
def flaeche(r): return abs(sum(r[i][0] * r[i - 1][1] - r[i - 1][0] * r[i][1] for i in range(len(r)))) / 2
def umfang(r): return sum(dist(r[i], r[i - 1]) for i in range(len(r)))
def mitte(r): return (sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r))
def drin(pt, r):
    x, y = pt; c = False
    for i in range(len(r)):
        (x1, y1), (x2, y2) = r[i - 1], r[i]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c
def achsen(r):
    cx, cy = mitte(r)
    sxx = sum((p[0] - cx) ** 2 for p in r); syy = sum((p[1] - cy) ** 2 for p in r); sxy = sum((p[0] - cx) * (p[1] - cy) for p in r)
    a = 0.5 * math.atan2(2 * sxy, sxx - syy)
    u = (math.cos(a), math.sin(a))
    pu = [(p[0] - cx) * u[0] + (p[1] - cy) * u[1] for p in r]; pv = [-(p[0] - cx) * u[1] + (p[1] - cy) * u[0] for p in r]
    return a, max(pu) - min(pu), max(pv) - min(pv)
def huelle(ps):
    ps = sorted(set(ps))
    if len(ps) < 3: return ps
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in ps:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(ps):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 0: hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]
def ringe(el, P):
    if el["type"] == "way": return [[P(p) for p in el.get("geometry", [])]]
    if el["type"] != "relation": return []
    segs = [[P(p) for p in m["geometry"]] for m in el.get("members", []) if m.get("type") == "way" and m.get("role") in ("outer", "") and m.get("geometry")]
    out = []
    while segs:
        r = segs.pop(0)
        weiter = True
        while weiter and dist(r[0], r[-1]) > 0.5:
            weiter = False
            for i, s in enumerate(segs):
                if dist(r[-1], s[0]) < 0.5: r += s[1:]
                elif dist(r[-1], s[-1]) < 0.5: r += s[::-1][1:]
                elif dist(r[0], s[-1]) < 0.5: r = s[:-1] + r
                elif dist(r[0], s[0]) < 0.5: r = s[::-1][:-1] + r
                else: continue
                segs.pop(i); weiter = True; break
        out.append(r)
    return out


STAND_RX = re.compile(r"stand|trib(ü|u)ne|kurve|curva|tribuna|grada|gol|fondo|\bend\b|kop|gegengerade|bank|terrace|virage|block|sektor", re.I)
KOMPASS = ["O", "N", "W", "S"]  # pitch-relative direction → compass, by the angle of the outward normal


def auswerten(h, d, kapazitaet):
    """The layout from the Overpass answer: sides (long side 1, end 1, long side 2, end 2), corners, shape, track."""
    la0, lo0 = float(h["lat"]), float(h["lon"])
    k = math.cos(math.radians(la0))
    P = lambda p: ((p["lon"] - lo0) * 111320 * k, (p["lat"] - la0) * 110540)
    els = d["elements"]
    tg = lambda e: e.get("tags", {})
    stadien = [e for e in els if tg(e).get("leisure") == "stadium" and e["type"] != "node"]
    st = next((e for e in stadien if e["type"] == h["osm_type"] and e["id"] == int(h["osm_id"])), None)
    if st is None and stadien: st = min(stadien, key=lambda e: math.hypot(*mitte(max(ringe(e, P), key=len))) if ringe(e, P) else 1e9)
    if st is None: return None
    sr = max(ringe(st, P), key=lambda r: flaeche(r) if len(r) > 2 else 0)
    if len(sr) < 3: return None
    def nah(r):
        c = mitte(r)
        return drin(c, sr) or min(dist(c, p) for p in sr) < 25
    objs = [(e, r) for e in els if e is not st for r in ringe(e, P)[:1] if len(r) > 2 and nah(r)]
    plaetze = [(e, r) for e, r in objs if tg(e).get("leisure") == "pitch" and flaeche(r) > 3000]
    platz = max(plaetze, key=lambda x: flaeche(x[1]), default=None)
    bahn = any(tg(e).get("leisure") == "track" or "athletics" in tg(e).get("sport", "") for e, r in objs)
    ist_tribuene = lambda e: (tg(e).get("building") in ("grandstand", "stadium", "roof", "yes") or "building:part" in tg(e)) and tg(e).get("man_made") != "tower" and tg(e).get("building:part") != "tower"
    tribuenen = [(e, r) for e, r in objs if ist_tribuene(e) and flaeche(r) > 80]
    pc = mitte(platz[1]) if platz else mitte(sr)
    pa, pl, pw = achsen(platz[1]) if platz else (achsen(sr)[0], 105.0, 68.0)
    pl, pw = max(pl, 90.0), max(pw, 55.0)
    u = (math.cos(pa), math.sin(pa))
    lok = lambda p: ((p[0] - pc[0]) * u[0] + (p[1] - pc[1]) * u[1], -(p[0] - pc[0]) * u[1] + (p[1] - pc[1]) * u[0])
    # one polygon (the outline or one building) around the whole pitch: only the outline is known
    umriss = not tribuenen or (len(tribuenen) == 1 and drin(pc, tribuenen[0][1]))
    quellen = [(st, sr)] if not tribuenen else tribuenen
    rand = 70.0 if not tribuenen else 120.0
    # 2 m raster: each stand cell falls into a side (beyond one pitch line), a corner (beyond both) or the pitch
    zellen = {}  # region -> [(depth, element)]
    hp = []
    for e, r in quellen:
        xs = [p[0] for p in r]; ys = [p[1] for p in r]
        for gx in range(int(min(xs)) // 2 * 2, int(max(xs)) + 2, 2):
            for gy in range(int(min(ys)) // 2 * 2, int(max(ys)) + 2, 2):
                if not drin((gx, gy), r): continue
                a, c = lok((gx, gy))
                ua, uc = abs(a) - pl / 2 - 3, abs(c) - pw / 2 - 3
                if (ua < 0 and uc < 0) or max(ua, uc) > rand: continue
                if ua >= 0 and uc >= 0: reg = ("e", (0 if a > 0 else 1) * 2 + (0 if c > 0 else 1))
                elif uc >= 0: reg = ("s", 0 if c > 0 else 2)
                else: reg = ("s", 1 if a > 0 else 3)
                zellen.setdefault(reg, []).append((max(ua, uc), e))
                hp.append((gx, gy))
    gesamt = sum(len(v) for v in zellen.values()) or 1
    def kompass(seite):
        # outward normal of the side in the local frame → angle in the world
        n = [(0, 1), (1, 0), (0, -1), (-1, 0)][seite]
        wx, wy = n[0] * u[0] - n[1] * u[1], n[0] * u[1] + n[1] * u[0]
        return KOMPASS[round(math.degrees(math.atan2(wy, wx)) / 90) % 4]
    seiten = []
    for s in range(4):
        z = zellen.get(("s", s), [])
        tiefe = sorted(t for t, _ in z)[int(len(z) * 0.95)] if z else 0
        flaechen = {}
        for _, e in z: flaechen[id(e)] = (flaechen.get(id(e), (0, e))[0] + 1, e)
        haupt = max(flaechen.values(), key=lambda x: x[0], default=(0, None))[1]
        name = tg(haupt).get("name") if haupt is not None and haupt is not st else None
        hoehen = []
        for _, e in z:
            try: hoehen.append(float(re.sub(r"[^0-9.]", "", tg(e).get("height", "")) or "x"))
            except ValueError: pass
        hoehe = max(hoehen, default=None)
        # tiers from the stand's height where it is mapped, else from its depth (rough: deep single tiers count as two)
        raenge = (1 if hoehe < 14 else 2 if hoehe < 26 else 3) if hoehe else (1 if tiefe < 18 else 2 if tiefe < 34 else 3)
        dach = any(tg(e).get("building") == "roof" or tg(e).get("roof:shape") or tg(e).get("covered") == "yes" for _, e in z) or None
        seiten.append({"richtung": kompass(s), "da": len(z) * 4 >= 250, "name": name, "tiefe_m": round(tiefe), "raenge": raenge,
                       "dach": dach, "anteil": round(len(z) / gesamt, 3)})
    ecken = [len(zellen.get(("e", i), [])) * 4 >= 120 for i in range(4)]
    # corner order: long side 1/end 1, end 1/long side 2, long side 2/end 2, end 2/long side 1 (as the sides go round)
    ecken = [ecken[0], ecken[1], ecken[3], ecken[2]]
    hu = huelle([(round(x), round(y)) for x, y in hp]) if hp else []
    rund = round(4 * math.pi * flaeche(hu) / umfang(hu) ** 2, 2) if len(hu) > 2 else 0
    qualitaet = "umriss" if umriss else ("gut" if platz and len(tribuenen) >= 2 else "geschaetzt")
    cap = kapazitaet or (int(re.sub(r"[^0-9]", "", tg(st)["capacity"])) if re.sub(r"[^0-9]", "", tg(st).get("capacity", "")) else None)
    osm = f"{st['type']}/{st['id']}"
    return {"osm": osm, "osm_name": tg(st).get("name"), "kapazitaet": cap,
            "form": "rund" if rund >= 0.95 or osm in RUND else "eckig", "rundheit": rund, "laufbahn": bahn,
            "seiten": seiten, "ecken": ecken, "ecken_anteil": round(sum(len(zellen.get(("e", i), [])) for i in range(4)) / gesamt, 3),
            "qualitaet": qualitaet}


def main():
    vf = tomllib.loads(VF.read_text())["clubs"]
    out = {}
    for club, c in vf.items():
        st = c.get("stadium")
        if not st or not st.get("name"): continue
        if LIGEN and c.get("league") not in LIGEN: continue
        print(club, "-", st["name"], file=sys.stderr)
        h, sicher = suchen(st, c.get("country", ""), club)
        e = {"stadion": st["name"], "stadt": st.get("city"), "liga": c.get("league"), "name_local": c.get("name_local"),
             "kapazitaet": st.get("capacity"), "treffer": "fehlt"}
        if h:
            d = umgebung(h)
            a = auswerten(h, d, st.get("capacity")) if d else None
            if a: e.update(a, treffer="sicher" if sicher else "unsicher")
        out[club] = e
    ZIEL.parent.mkdir(parents=True, exist_ok=True)
    ZIEL.write_text(json.dumps({"quelle": "© OpenStreetMap contributors, ODbL 1.0 (openstreetmap.org/copyright)", "vereine": out}, ensure_ascii=False, indent=1) + "\n")
    z = {}
    for e in out.values(): z[(e["treffer"], e.get("qualitaet"))] = z.get((e["treffer"], e.get("qualitaet")), 0) + 1
    print(len(out), "Vereine:", ", ".join(f"{a}/{b}: {n}" for (a, b), n in sorted(z.items(), key=str)), file=sys.stderr)


if __name__ == "__main__":
    main()
