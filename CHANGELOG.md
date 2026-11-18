# Änderungen

Das Projekt trägt dieselbe Versionsnummer wie das Handbuch „Python Aufbau“. Jede Version ist im Git-Repository als Tag hinterlegt (`v1.0`, `v1.1` …).

```bash
git checkout v1.0      # genau diesen Stand auschecken
git diff v1.0 v1.1     # Änderungen zwischen zwei Ständen
```

## v1.0 – 18.11.2026

Handbuch Version 1.0 (erste Fassung).

- Übungsserver „Stadtgespräch Musterstadt“ (nur Standardbibliothek): Forum als HTML, Live-Seite mit JavaScript, JSON-API mit API-Schlüssel, Paginierung nach Seiten und mit Cursor, Rate-Limit (429 mit `Retry-After`), Störungs- und Langsam-Endpunkt, POST.
- Module je Kapitel: `abruf`, `scraping`, `browser`, `muster`, `zeit`, `verlauf`, `sammlung`, `auswertung`, `kette`.
- Fiktive Daten: 120 Forumsbeiträge, Chrome-ähnlicher Browserverlauf, Messenger-Datenbank mit Apple-Zeit, Hinweise als CSV (Windows-1252), Bankauskunft als Excel.
- Beispielskripte `beispiele/k03_…` bis `k11_…`, Übungen Ü1–Ü12, Übungswerkzeug `linkpruefer`.
- 73 Tests mit pytest (davon 3 mit Playwright/Chromium).
