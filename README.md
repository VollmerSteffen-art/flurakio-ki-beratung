# Flurakio KI-Beratung

**Abläufe in Betrieben aufnehmen, KI-Potenzial berechnen, Bericht, Angebot und Rechnung schreiben. Kostenlos, offen, nur auf deinem Mac.**

Flurakio KI-Beratung ist ein Arbeitsprogramm für Beraterinnen und Berater, die kleinen und mittleren Betrieben zeigen, wo Automatisierung und KI Zeit sparen. Du nimmst die Abläufe eines Kunden mit Zeiten und Häufigkeit auf, das Programm rechnet aus, wie viele Stunden und wie viel Geld im Jahr drinstecken, und macht daraus einen fertigen Bericht als PDF. Angebote und Rechnungen mit E-Rechnung gehören dazu.

Ein Projekt von [Flurakio](https://flurakio.de): Programme, mit KI entwickelt, kostenlos für alle, Code offen.

## Herunterladen

Neueste Version unter **Releases** auf dieser Seite: Datei `Flurakio-KI-Beratung.dmg`.

1. Datei öffnen und „Flurakio KI-Beratung“ in den Ordner „Programme“ ziehen.
2. **Erster Start:** Das Programm ist nicht bei Apple beglaubigt (das kostet eine Jahresgebühr, das Programm soll kostenlos bleiben). macOS fragt deshalb beim ersten Öffnen nach:
   - Programm einmal öffnen, die Meldung mit „Fertig“ schließen.
   - Systemeinstellungen → Datenschutz & Sicherheit → ganz unten „Dennoch öffnen“.
3. Unter **Einstellungen** deine Firmendaten eintragen. Sie stehen auf jedem PDF oben, unten und in der E-Rechnung.

Voraussetzung: macOS 13 (Ventura) oder neuer, Apple Silicon oder Intel.

## Was das Programm kann

- **Kunden** mit Abläufen, Arbeitsschritten, Zeiten, Häufigkeit und Mitarbeitern. Stundensatz, Wochenstunden und Arbeitswochen sind einstellbar.
- **Berechnung:** mögliche Ersparnis je Woche und Jahr, Wert in Euro, ab wann sich die Umsetzung rechnet.
- **Berichte** aus sechs Vorlagen, Ziele mit Kennzahlen, Konzepte, Vergleich von Umsetzungspartnern.
- **Angebote und Rechnungen** mit freien Positionen, Rechnungen als PDF mit eingebetteter E-Rechnung (ZUGFeRD), Storno.
- **Protokoll** je Kunde, auch als PDF. **Leitfaden** mit Fragen fürs Erstgespräch und zum Bewerten.
- Jedes PDF öffnet zuerst in einer Ansicht. Von dort: speichern, herunterladen, in Apple Mail vorbereiten, drucken.
- Alles liegt im Ordner `Flurakio KI-Beratung` in deinem Benutzerordner, jeden Tag eine Sicherung. Nichts geht ins Internet.

## Ehrlich gesagt: noch nicht geprüft

- **E-Rechnung:** mit Testdaten im Prüfprogramm Mustang (Version 2.27.0) als gültig geprüft, nicht mit jedem Fall aus der Praxis. Ohne USt-IdNr. in den Einstellungen lehnen die Prüfprogramme die E-Rechnung ab (Regel BR-CO-26), das Programm warnt davor.
- **Rechenwerte** sind Schätzungen aus deinen Eingaben, keine Garantie. Die Berichtsvorlage sagt das auch so.
- **Intel-Macs:** Die App enthält eine Intel-Fassung, getestet wurde bisher nur auf Apple Silicon.
- Nutzung ohne Gewähr (siehe Lizenz). Das Programm ersetzt keine Steuer- oder Rechtsberatung.

## Selbst bauen (für Entwickler)

Benötigt: Xcode (kostenlos im Mac App Store).

```bash
./scripts/fetch_python.sh   # lädt Python von python-build-standalone und prüft die Prüfsummen
./scripts/build_app.sh      # baut build/Flurakio KI-Beratung.app
./scripts/build_dmg.sh      # packt build/Flurakio-KI-Beratung.dmg
```

Die Oberfläche lässt sich ohne App im Browser ansehen: `web/index.html?beispiel` (mit erfundenen Beispieldaten, PDFs gehen dort nicht).
Aufbau des Codes: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Mitmachen

Fehler oder Ideen bitte unter **Issues** melden, Verbesserungen gerne als Pull Request.

## Lizenz

[MIT-Lizenz](LICENSE): kostenlos nutzen, ändern, weitergeben. Mitgelieferte fremde Teile (Python, Schrift Bitstream Vera) siehe [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

---

## English

Free Mac app for AI/automation consultants: record a client's processes with times and frequency, calculate potential savings, and produce reports, offers and invoices (with embedded ZUGFeRD e-invoice) as PDF. German user interface. Runs only locally (WebKit window, bundled Python for PDFs), no account, no cloud. Download `Flurakio-KI-Beratung.dmg` from **Releases**; the app is ad-hoc signed, not notarized: on first launch use System Settings → Privacy & Security → "Open Anyway". MIT licensed.
