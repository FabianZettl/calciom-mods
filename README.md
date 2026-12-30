# CalcioM-Pakete

Datenpakete für [CalcioM](https://github.com/FabianZettl/calciom). CalcioM selbst kommt ohne diese Daten. Beim ersten Start lädt es alle Pakete von hier mit einem Knopf, sie gehören zur Einrichtung. Danach hält CalcioM sie bei jedem Start aktuell. Unter **Einstellungen › Pakete** stehen sie in vier Gruppen, mit Quelle und Lizenz jedes Pakets. (CalcioM bis 2.0.0 fragt noch, welche Pakete geladen werden sollen.)

### Clubs & People (`clubs`)

| Paket | Inhalt |
|---|---|
| `echte-laufbahnen` | echte Vereinsstationen mit Spielen und Toren bis einschließlich 2025/26 für rund 13.800 Spieler der FL27-Welt, Leihen markiert, aus der englischen Wikipedia (CC BY-SA 4.0), ab der nächsten CalcioM-Version nach 1.1.1 |
| `echte-vereinsfuehrung` | Präsidenten, Vorstände, Sportdirektoren, Stadion- und Trainingsgeländenamen |
| `echte-sportdirektoren` | 100 echte Sportdirektoren mit Verein und Quellen; Vorlieben und Arbeitsweise sind erfundene Spielwerte, keine Bewertung und keine Aussage der realen Person, ab CalcioM 2.4.1 |
| `echte-personalfotos` | Fotos von Präsidenten, Vorständen, Sportdirektoren und Trainerteams aus Wikimedia Commons, nur CC0, Public Domain, CC BY und CC BY-SA, Urheber und Lizenz je Bild in `QUELLEN.txt`; am besten zusammen mit `echte-vereinsfuehrung`, ab der nächsten CalcioM-Version nach 2.0.0 |
| `echte-trainer` | echte Vereins- und Nationaltrainer |
| `echte-vereinsgeschichte` | Titel, Legenden, Rekorde, Derbys von 145 Vereinen und Laufbahnen von 305 Spielern, ab CalcioM 1.0 |
| `echte-presse` | echte Zeitungen, Sender, Podcasts und Journalisten |
| `echte-sponsoren` | echte Sponsoren je Land und Liga (zehn Länder, erste und zweite Liga) mit Größe, Branche und Budget; die Budgets sind Schätzungen, keine Logos, ohne Wettanbieter, ab CalcioM 1.0 |
| `echte-partnervereine` | echte Kooperationen und zweite Mannschaften |

### Competitions (`competitions`)

| Paket | Inhalt |
|---|---|
| `realistischer-spielplan` | echte Paarungen und Termine 2026/27 von acht Ligen, aus openfootball (CC0), ab CalcioM 0.9 |
| `echte-wertungen` | UEFA-Länder- und Vereinswertung je Saison seit 2022/23, Klub- und FIFA-Weltrangliste, Europapokal-Teilnehmer und Nations-League-Gruppen 2026/27, voll wirksam ab CalcioM 1.0 |
| `echte-wettbewerbe` | echte Liga-, Pokal- und Wettbewerbsnamen |
| `liga-regeln-gigapack` | Ligamodi (Runden, Teilungen) für acht Ligen der Gigapack-Welt, Näherungen nach den Daten des Gigapacks, ab der nächsten CalcioM-Version nach 1.3.0 |

### Stadiums & Kits (`stadiums`)

| Paket | Inhalt |
|---|---|
| `kit-markenlogos` | Referenzlogos von Ausrüstermarken und Sponsoren für das Kit Studio, ab CalcioM 1.0.1 (von dcMario83) |
| `stadien` | echter Aufbau der Vereinsstadien für den Stadionplan (rund oder eckig, Laufbahn, Tribünen mit Namen und Größe, geschlossene Ecken), aus OpenStreetMap (© OpenStreetMap-Mitwirkende, ODbL 1.0), ab der nächsten CalcioM-Version nach 1.7.0 |

### Live Season (`live`)

| Paket | Inhalt |
|---|---|
| `live-quellen` | nur Adressen und Vereinslisten für den Live-Start (Karriere am heutigen Tag der echten Saison), keine Daten; liest beim Start OpenLigaDB (ODbL), ab der nächsten CalcioM-Version nach 1.8.0 |
| `echte-saison-live` | Ergebnisse, Punktabzüge und Torjäger der laufenden Saison von 15 Ligen aus der englischen Wikipedia (CC BY-SA 4.0), täglich neu gebaut (`tools/saisonstand.py`, `.github/workflows/saisonstand.yml`), nur zusammen mit `live-quellen` |
| `spielerwerte-fminside` | Werte von rund 61.000 Spielern, wie sie fminside.net veröffentlicht (nur zum privaten Gebrauch, die Werte gehören ihren Inhabern); nur für Spieler, die ein Live-Start neu anlegt, ab der nächsten CalcioM-Version nach 1.8.0 |

**Nur Daten.** Keine Programme, keine Skripte und nie Dateien aus Football Life, PES, eFootball oder FC (Datenbanken, CPKs, Gesichter, Trikots). Namen und Marken gehören ihren Inhabern. Die Daten stammen aus öffentlichen Quellen (vor allem Wikipedia, openfootball, kassiesa.net, FIFA und OpenStreetMap) und sind nur zum privaten Gebrauch gedacht.

## Format

Ein Paket ist ein Ordner `pakete/<id>/` mit `calciom-paket.toml` und Datendateien (`.toml`, `.json`, `.png`, `.dds`, `.ogg`, `.txt`, `.csv`, zusammen höchstens 50 MB).

```toml
[paket]
id = "echte-presse"          # gleich dem Ordnernamen, klein, mit Bindestrichen
name = "Echte Presse"
art = "presse"
gruppe = "clubs"             # clubs, competitions, stadiums oder live: die Gruppe in CalcioM
pflicht = true               # gehört zur Einrichtung; gilt nur in dieser Quelle, fremde Quellen sind nie Pflicht
version = "1.0.0"            # bei jeder Änderung erhöhen, dann bietet CalcioM ein Update an
autor = "Name"
lizenz = "…"                 # Pflicht, ohne Lizenz wird das Paket nicht angeboten
calciom = ">=0.7"            # älteres CalcioM installiert das Paket nicht
beschreibung = "Ein Satz, was drin ist"
hinweis = "Was man vor dem Laden wissen sollte (echte Personen, Marken)"
```

Die Dateien liegen im Paket unter dem Pfad, unter dem CalcioM sie sonst eingebaut hat (zum Beispiel `medienpool.json`, `regeln/pokalnamen.toml`). Ein Paket ersetzt die neutrale Datei des Programms.

`katalog.json` listet jedes Paket mit jeder Datei, ihrer Größe und ihrer SHA-256-Prüfsumme. CalcioM lädt Datei für Datei und installiert ein Paket nur, wenn alle Prüfsummen stimmen. Nach jeder Änderung:

```
python3 -I tools/katalog.py
```

Das Skript lehnt Programme und Spieldateien ab.

## Eigene Quelle

Jede Adresse einer `katalog.json` mit diesem Aufbau (daneben ein Ordner `pakete/`) ist eine Quelle, auch ein lokaler Ordner (`file:///…/katalog.json`). Fremde Quellen trägt man in CalcioM selbst ein und bestätigt einen Hinweis.
