# Kontrollierte Pilotläufe ab dem 188M-Zustand

## Zweck

Drei voneinander getrennte Fortsetzungen sollen den Einfluss des Weiterlernens und einer einzelnen Verbindungsentfernung untersuchen. Jede startet bytegenau vom selben 188.000.000-Episoden-Checkpoint.

## Gemeinsame Bedingungen

- Quelle: GitHub Actions #49349852405, Artefakt #16792326087.
- Checkpoint-SHA-256: `bd3c9d5b70dcd9cde08d0516718ee94fa68f6ef512ae2cdf9408ff9943f234cc`.
- Observer-SHA-256: `9dbcd8d748706fb0dfee4f20c50b221a8e0767d4513bd47350e8e76a4ea7dab1`.
- Seed 17, Arm `adaptive_damage`, Schadensintervall 1.000.000, maximal 45 Runden.
- Jeder Arm läuft als Pilot bis 189.000.000 Episoden.
- Beobachtung alle 1.000 Episoden; jeder Arm erhält getrennte Checkpoints, Receipts und Observer-Dateien.

## Drei Arme

1. **Baseline:** unveränderte Fortsetzung einschließlich Lernen und Schadensmechanik.
2. **Lernen eingefroren:** ausschließlich die Lernupdates werden nach erfolgreichem Laden des Checkpoints deaktiviert. Alle anderen gespeicherten Zustände und Policies bleiben geprüft und unverändert.
3. **Einzelablation:** Lernen und Schadensmechanik bleiben aktiv. Vorab wird lesend die aktive Verbindung mit dem höchsten absoluten Gewicht über alle drei Agenten bestimmt. Gleichstände werden deterministisch nach Agent, Layer, Zeile und Spalte aufgelöst. Genau diese eine Verbindung wird vor der ersten Episode deaktiviert.

Die Ablation ist ein einmaliger Start-Eingriff. Die reguläre Schadensmechanik bleibt aktiv und kann während der Million Episoden weitere Verbindungen beschädigen; diese Ereignisse werden getrennt von der geplanten Ablation gezählt.

## Beweisanforderungen

- Der Planer liest den 188M-Checkpoint nur und gibt Zielkoordinate, Gewicht sowie Vorher-Hashes aus.
- Alle drei Arme müssen denselben Quellcheckpoint-Hash, Seed und Simulationsparameter bestätigen.
- Der Freeze-Arm muss identische Gewichts-Hashes und Update-Zähler wie am 188M-Ausgangspunkt behalten.
- Die Baseline muss tatsächliche Lernupdates und mindestens eine Gewichtsänderung zeigen.
- Die Ablation muss vor dem Simulationsstart genau ein Maskenbit ändern; Zielkoordinate, Gewicht und Vorher-/Nachher-Hashes werden im Receipt festgehalten.
- Checkpoint- und Observer-Hashes werden unabhängig geprüft; jeder Observer wird mit dem separaten Auditor kontrolliert.
- Der Kontrolllauf ist ein Pilot. Ein einzelner Durchgang pro Arm begründet noch keine allgemeine Kausalaussage; dafür sind Replikationen und eine vorab definierte statistische Auswertung erforderlich.

## Grenzen

Der Versuch ist ein deterministisches, nichtsprachliches C++-Modell. Er misst weder subjektives Erleben noch Bewusstsein. Der historische 188M-Bytegleichheitsstatus bleibt `UNVERIFIED`; verwendet wird die verifizierte rekonstruierte Fortsetzung ab 150M.
