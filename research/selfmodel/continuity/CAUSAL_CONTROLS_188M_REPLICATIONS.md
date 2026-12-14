# Vorregistrierte Replikation der Kausalkontrollen ab 188M

## Zweck und Reichweite

Der Pilot mit Seed 17 ist technischer Machbarkeitsnachweis, keine Kausalevidenz. Diese bestätigende Folgestudie variiert acht zukünftige Zufallsstrom-Forks nach demselben rekonstruierten 188M-Checkpoint. Sie untersucht Interventionseffekte **bedingt auf genau diesen gelernten Zustand**. Sie repliziert nicht acht unabhängige Trainingsgeschichten.

Historische Bytegleichheit des 188M-Checkpoints bleibt `UNVERIFIED`. Der Ausgangscheckpoint wird unverändert geladen und SHA-256-validiert.

## Replikate und Kontrollarme

Vorab aus `random.Random(20261214).sample(range(1, 2**32), 8)` (Python 3.12) gezogene Seeds: 395260311, 1308681587, 1469547459, 310440289, 3785977671, 163121215, 1024637813, 708683278. Die Liste wurde vor Ergebnisbeobachtung fixiert. Seed 17 ist ausschließlich Pilotmaterial.

Nach dem strikten Resume-Vertrag werden drei Policy-RNGs und drei Läsions-RNGs mit `seedmix(replicate_seed, agent, stream)` neu initialisiert. Gewichte, Biases, Masken, Läsionszähler, Gedächtnis, Episoden-/Ereigniszähler, Quell-Seed und historische Hash-Kette werden nicht verändert. Alle drei Arme desselben Replikats erhalten dieselben sechs RNG-Startzustände. Die Receipt-SHA `continuation_rng_sha256` bindet diese sechs Zustände; gleiche Seeds müssen in allen Armen dieselbe SHA erzeugen, verschiedene Seeds unterschiedliche.

Pro Replikat:
1. Baseline: normales Lernen und Schadensmechanik.
2. Freeze: Lernen nach Resume aus, alle anderen gespeicherten Zustände bleiben erhalten.
3. Einzelablation: vorab festgelegte Verbindung Agent 2 / `w1` / Zeile 0 / Spalte 7 deaktiviert; Lernen und reguläre Schadensmechanik bleiben aktiv.

Jeder Arm läuft von 188M auf 189M Episoden. Gesamtumfang: acht Replikate, 24 getrennte Fortsetzungen, eine Million Episoden je Arm. Keine vorzeitige Beendigung anhand von Zwischenresultaten.

## Primäre Auswertung

Primäre Zielgröße: inkrementeller Gewinnanteil von Agent 2 in der zusätzlichen Million Episoden. Der kumulative 188M-Ausgangszähler wird vor der Berechnung abgezogen. Die Stichprobeneinheit ist das Replikat, niemals die einzelne Episode.

Primäre Kontraste: Baseline minus Freeze sowie Baseline minus Einzelablation. Für beide werden die acht gepaarten Seed-Differenzen, Mittelwert, Median, Stichproben-SD, 95%-t-Intervall (df=7), exakter zweiseitiger gepaarter Vorzeichenwechsel-Permutationstest unter Symmetrie-Nullhypothese und Holm-korrigierter p-Wert berichtet. Alle acht Replikate werden ausgewertet; fehlgeschlagene Läufe werden als fehlend dokumentiert und nicht still ersetzt.

Sekundär und explorativ: Agent-0/1-Gewinnanteile, Unentschieden, effektive Hilfsmatrix, Angriffe auf Agent 2, Updates, aktive Verbindungen und Läsionen.

## Regressionen und Beweisgrenzen

- RNG-Fork-Test: gleicher Replikat-Seed -> gleiche sechs RNG-Zustände; verschiedene Seeds -> verschiedene RNG-Digests.
- Modellgewichte, Masken, Updates und Läsionszähler bleiben beim RNG-Fork unverändert.
- C++-Build, Continuity-, Freeze-, Ablations- und Python-Regressionen müssen grün sein, bevor der marker-gesteuerte Lauf startet.
- Jede Arm-Receipt-, Checkpoint- und Observer-Prüfsumme wird unabhängig geprüft.
- Keine Bewusstseins- oder Erlebnisinferenz. Ein statistischer Befund gilt nur für Fortsetzungen dieses einen rekonstruierten Checkpoints.
