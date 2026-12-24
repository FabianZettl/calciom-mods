#!/usr/bin/env python3
"""Builds pakete/echte-personalfotos (fotos/*.png, personalfotos.json, QUELLEN.txt) from tools/personalfotos-auswahl.json.
The selection was checked by hand: each entry names the club and person as in echte-vereinsfuehrung, the Commons file with
author and licence, and the square cut-out as [left, top, side] in parts of the width, height, width of the picture.
Pictures are only cropped and scaled down. A photo already in the pack is kept; a new one needs its original in <folder>,
named by the first 12 digits of the md5 of the Commons file name. Needs Pillow.
Run: python3 -I tools/personalfotos.py <folder>, then python3 -I tools/katalog.py"""
import hashlib, json, pathlib, re, sys, tomllib, unicodedata
from PIL import Image, ImageOps

ROOT = pathlib.Path(__file__).resolve().parent.parent
ZIEL, SEITE = ROOT / "pakete/echte-personalfotos", 256
FREI = re.compile(r"(CC0|Public domain|CC BY(-SA)? \d\.\d( [a-z]{2})?)$")
KOPF = """Photos of club presidents, directors and coaches - sources and licences
Fotos von Präsidenten, Direktoren und Trainern - Quellen und Lizenzen

EN: All pictures come from Wikimedia Commons. Each one was cropped to the face and scaled; nothing else was changed.
Every picture keeps its own licence, named below with its author. Cropped CC BY-SA pictures stay under the same CC BY-SA
licence. The people shown and the authors do not endorse CalcioM. If you are shown here and do not want that, open an
issue at github.com/FabianZettl/calciom-mods and the photo will be removed.

DE: Alle Bilder stammen von Wikimedia Commons. Jedes wurde auf das Gesicht zugeschnitten und skaliert, sonst nichts
geändert. Jedes Bild behält seine eigene Lizenz, die unten mit dem Urheber steht. Zugeschnittene CC-BY-SA-Bilder bleiben
unter derselben CC-BY-SA-Lizenz. Die Abgebildeten und die Urheber unterstützen CalcioM nicht. Wer hier abgebildet ist und
das nicht möchte, meldet sich unter github.com/FabianZettl/calciom-mods, dann wird das Foto entfernt.
"""

def schluessel(e):
    s = "".join(c for c in unicodedata.normalize("NFKD", f"{e['verein']} {e['name']}".translate(str.maketrans("ıøłđß", "iolds"))) if not unicodedata.combining(c))
    return "-".join(re.findall(r"[a-z0-9]+", s.lower()))

def main():
    clubs = tomllib.loads((ROOT / "pakete/echte-vereinsfuehrung/vereinsfuehrung.toml").read_text())["clubs"]
    auswahl = sorted(json.loads((ROOT / "tools/personalfotos-auswahl.json").read_text()), key=schluessel)
    (ZIEL / "fotos").mkdir(parents=True, exist_ok=True)
    fotos, quellen, fehler = [], [KOPF], []
    for e in auswahl:
        k = schluessel(e)
        if not any(p["name"] == e["name"] for p in clubs[e["verein"]]["people"]): fehler.append(f"{k}: nicht in vereinsfuehrung.toml")
        if not FREI.match(e["lizenz"]) or not e["urheber"] or (e["lizenz"] != "Public domain" and not e["lizenz_url"]): fehler.append(f"{k}: Lizenz oder Urheber {e['lizenz']!r}")
        ziel = ZIEL / "fotos" / f"{k}.png"
        if not ziel.exists():
            q = pathlib.Path(sys.argv[1]) / hashlib.md5(e["commons_datei"].encode()).hexdigest()[:12]
            if not q.exists(): fehler.append(f"{k}: Original fehlt ({q})"); continue
            im = ImageOps.exif_transpose(Image.open(q)).convert("RGB")
            l, o, s = e["ausschnitt"][0] * im.width, e["ausschnitt"][1] * im.height, e["ausschnitt"][2] * im.width
            im.crop(tuple(map(round, (l, o, l + s, o + s)))).resize((SEITE, SEITE), Image.LANCZOS).save(ziel, optimize=True)
        fotos.append({"schluessel": k, "verein": e["verein"], "verein_lokal": clubs[e["verein"]]["name_local"], "name": e["name"], "datei": f"fotos/{k}.png", "urheber": e["urheber"], "lizenz": e["lizenz"], "lizenz_url": e["lizenz_url"], "seite": e["seite"], "bearbeitung": "zugeschnitten"})
        quellen.append(f"{e['name']} ({e['verein']})\n  fotos/{k}.png, cropped / zugeschnitten\n  Author / Urheber: {e['urheber']}\n  Licence / Lizenz: {e['lizenz']}{' - ' + e['lizenz_url'] if e['lizenz_url'] else ''}\n  Original: {e['seite']}\n")
    if len({f["schluessel"] for f in fotos}) != len(fotos): fehler.append("Schlüssel doppelt")
    if fehler: sys.exit("\n".join(fehler))
    for f in (ZIEL / "fotos").glob("*.png"):
        if f"fotos/{f.name}" not in {x["datei"] for x in fotos}: f.unlink()  # no longer selected
    (ZIEL / "personalfotos.json").write_text(json.dumps({"fotos": fotos}, ensure_ascii=False, indent=1) + "\n")
    (ZIEL / "QUELLEN.txt").write_text("\n".join(quellen))
    print(len(fotos), "Fotos,", round(sum(f.stat().st_size for f in ZIEL.rglob("*") if f.is_file()) / 1e6, 1), "MB")
main()
