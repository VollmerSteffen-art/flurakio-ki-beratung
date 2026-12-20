# How Flurakio KI-Beratung is built

One HTML page in a Mac window, plus small Python scripts that draw the PDFs. No server, no framework, no database.

```
flurakio-ki-beratung/
├── mac/main.swift        Mac window (WebKit). Bridge "fl" for what a web page may not do:
│                         load/save the data file, build PDFs, PDF preview window, Apple Mail, Finder
├── web/index.html        the whole user interface (HTML, CSS, JavaScript in one file)
├── belege/               PDF drawing, Python standard library only
│   ├── dokument_bauen.py entry point: JSON on stdin -> PDF (reports, protocol, concept; offers/invoices via beleg_bauen)
│   ├── beleg_bauen.py    letterhead, offers, invoices (PDF/A-3)
│   ├── bericht.py        charts and tables for reports
│   ├── e_pdfa.py, e_zugferd.py, e_erechnung.py   PDF/A-3, ZUGFeRD (EN 16931), XRechnung
│   └── schriften/        Bitstream Vera font (free license)
├── Resources/            Info.plist, app icon
└── scripts/              fetch_python.sh, build_app.sh, build_dmg.sh
```

## Flow

1. The window loads `web/index.html` from the app bundle.
2. The page calls `window.webkit.messageHandlers.fl.postMessage({a: ...})`; `main.swift` answers.
3. Data: `~/Flurakio KI-Beratung/KI_Beratung_Daten.json`, one backup per day in `_Sicherungen/`, PDFs in `Kunden/<number>_<company>/`.
4. PDFs: `main.swift` starts the bundled `Resources/python/<arch>/bin/python3 -I -B belege/dokument_bauen.py`,
   sends the data as JSON on stdin and opens the result in its own PDF window.

## Design decisions

- **Local only.** Nothing is sent anywhere; mails are only prepared in Apple Mail, the user presses send.
- **PDF first.** Every document is shown before it is saved or mailed.
- **Invoices are never overwritten.**
- **Code comments partly German.** The program grew from a German original.
