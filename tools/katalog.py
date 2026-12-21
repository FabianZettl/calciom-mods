#!/usr/bin/env python3
"""Builds katalog.json from pakete/*/calciom-paket.toml: every file with size and sha256.
Refuses programs and game files (only data may be in a pack). Run: python3 -I tools/katalog.py"""
import hashlib, json, pathlib, sys, tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
ERLAUBT = {".toml", ".json", ".png", ".dds", ".ogg", ".txt", ".csv"}
GRENZE = 50 * 1024 * 1024  # per pack
fehler, pakete = [], []
for ordner in sorted(p for p in (ROOT / "pakete").iterdir() if p.is_dir()):
    m = tomllib.loads((ordner / "calciom-paket.toml").read_text())["paket"]
    for k in ("id", "name", "art", "version", "lizenz", "beschreibung"):
        if not m.get(k): fehler.append(f"{ordner.name}: {k} fehlt")
    if m.get("id") != ordner.name: fehler.append(f"{ordner.name}: id passt nicht zum Ordner")
    dateien, summe = [], 0
    for f in sorted(x for x in ordner.rglob("*") if x.is_file()):
        rel = f.relative_to(ordner).as_posix()
        daten = f.read_bytes()
        if f.suffix.lower() not in ERLAUBT: fehler.append(f"{ordner.name}/{rel}: Dateityp nicht erlaubt")
        if daten[:5] == b"WESYS" or daten[:4] == b"CPK ": fehler.append(f"{ordner.name}/{rel}: Spieldatei")
        summe += len(daten)
        dateien.append({"pfad": rel, "groesse": len(daten), "sha256": hashlib.sha256(daten).hexdigest()})
    if summe > GRENZE: fehler.append(f"{ordner.name}: größer als 50 MB")
    pakete.append({**m, "groesse": summe, "dateien": dateien})
if fehler: sys.exit("\n".join(fehler))
katalog = {"name": "CalcioM packs", "name_de": "CalcioM-Pakete", "betreiber": "Fabian Zettl", "pakete": pakete}
(ROOT / "katalog.json").write_text(json.dumps(katalog, ensure_ascii=False, indent=1) + "\n")
print(f"{len(pakete)} Pakete, katalog.json geschrieben")
