# CalcioM-Pakete

Datenpakete für [CalcioM](https://github.com/FabianZettl/calciom). CalcioM selbst kommt ohne echte Namen. Wer sie möchte, lädt die Pakete hier im Spiel unter **Einstellungen › Pakete**. Beim ersten Öffnen fragt CalcioM, welche Pakete geladen werden sollen.

| Paket | Inhalt |
|---|---|
| `echte-presse` | echte Zeitungen, Sender, Podcasts und Journalisten |
| `echte-vereinsfuehrung` | Präsidenten, Vorstände, Sportdirektoren, Stadion- und Trainingsgeländenamen |
| `echte-wettbewerbe` | echte Liga-, Pokal- und Wettbewerbsnamen |
| `echte-trainer` | echte Vereins- und Nationaltrainer |
| `echte-partnervereine` | echte Kooperationen und zweite Mannschaften |
| `realistischer-spielplan` | echte Paarungen und Termine 2026/27 von acht Ligen, aus openfootball (CC0), ab CalcioM 0.9 |
| `echte-vereinsgeschichte` | Titel, Legenden, Rekorde, Derbys von 145 Vereinen und Laufbahnen von 305 Spielern, ab CalcioM 1.0 |
| `echte-wertungen` | UEFA-Länder- und Vereinswertung je Saison seit 2022/23, Klub- und FIFA-Weltrangliste, Europapokal-Teilnehmer und Nations-League-Gruppen 2026/27, voll wirksam ab CalcioM 1.0 |
| `echte-sponsoren` | echte Sponsoren je Land und Liga (zehn Länder, erste und zweite Liga) mit Größe, Branche und Budget; die Budgets sind Schätzungen, keine Logos, ohne Wettanbieter, ab CalcioM 1.0 |
| `echte-laufbahnen` | echte Vereinsstationen mit Spielen und Toren bis einschließlich 2025/26 für rund 13.800 Spieler der FL27-Welt, Leihen markiert, aus der englischen Wikipedia (CC BY-SA 4.0), ab der nächsten CalcioM-Version nach 1.1.1 |
| `liga-regeln-gigapack` | Ligamodi (Runden, Teilungen) für acht Ligen der Gigapack-Welt, Näherungen nach den Daten des Gigapacks, ab der nächsten CalcioM-Version nach 1.3.0 |
| `stadien` | echter Aufbau der Vereinsstadien für den Stadionplan (rund oder eckig, Laufbahn, Tribünen mit Namen und Größe, geschlossene Ecken), aus OpenStreetMap (© OpenStreetMap-Mitwirkende, ODbL 1.0), ab der nächsten CalcioM-Version nach 1.7.0 |
| `live-quellen` | nur Adressen und Vereinslisten für den Live-Start (Karriere am heutigen Tag der echten Saison), keine Daten; liest beim Start OpenLigaDB (ODbL), ab der nächsten CalcioM-Version nach 1.8.0 |
| `echte-saison-live` | Ergebnisse, Tabellen, Punktabzüge und Torjäger der laufenden Saison von 16 Ligen aus der englischen Wikipedia (CC BY-SA 4.0), täglich neu gebaut (`tools/saisonstand.py`, `.github/workflows/saisonstand.yml`), nur zusammen mit `live-quellen` |

**Nur Daten.** Keine Programme, keine Skripte und nie Dateien aus Football Life, PES, eFootball oder FC (Datenbanken, CPKs, Gesichter, Trikots). Namen und Marken gehören ihren Inhabern. Die Daten stammen aus öffentlichen Quellen (vor allem Wikipedia, openfootball, kassiesa.net, FIFA und OpenStreetMap) und sind nur zum privaten Gebrauch gedacht.

## Format

Ein Paket ist ein Ordner `pakete/<id>/` mit `calciom-paket.toml` und Datendateien (`.toml`, `.json`, `.png`, `.dds`, `.ogg`, `.txt`, zusammen höchstens 50 MB).

```toml
[paket]
id = "echte-presse"          # gleich dem Ordnernamen, klein, mit Bindestrichen
name = "Echte Presse"
art = "presse"
version = "1.0.0"            # bei jeder Änderung erhöhen, dann bietet CalcioM ein Update an
autor = "Name"
lizenz = "…"                 # Pflicht, ohne Lizenz wird das Paket nicht angeboten
calciom = ">=0.7"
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
