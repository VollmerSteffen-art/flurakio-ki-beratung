"""Flurakio KI-Beratung (freie Fassung): alle PDFs auf dem Briefpapier mit den Firmendaten des Nutzers.

Aufruf durch das Programm: JSON auf stdin, Antwort als JSON auf stdout.
  art "angebot" | "rechnung" | "storno"  -> beleg_bauen.bauen (Rechnung mit ZUGFeRD)
  art "bericht" | "protokoll" | "konzept" -> allgemeine Seiten aus Bausteinen, die das Programm zusammenstellt:
    {"art": "bericht", "modus": "vorschau"|"fest", "pdf": "...", "firma": {...}, "kunde": {...},
     "dok": {"titel1": "KI-Potenzial", "titel2": "im Betrieb", "nr": "KB-BE-2026-0001", "datum": "2026-12-18",
             "vorzeile": "Bericht", "meta": [["Kunde", "..."], ...],
             "bloecke": [{"typ": "text", "titel": "...", "text": "..."},
                         {"typ": "kennzahlen", "werte": [{"t": "Ersparnis", "w": "19 h", "s": "je Woche", "neon": true}]},
                         {"typ": "tabelle", "titel": "...", "spalten": [{"t": "Schritt", "b": 3}, {"t": "h/Woche", "b": 1, "r": true}],
                          "zeilen": [["...", "..."]], "balken": 2, "summe": ["Summe", "11,0"]},
                         {"typ": "liste", "titel": "...", "punkte": [{"t": "...", "s": "...", "chip": "hoch"}]}],
             "hinweis": "Beispiel mit erfundenen Daten"}}
Nur Python-Standardbibliothek, läuft mit /usr/bin/python3.
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beleg_bauen as BB
from beleg_bauen import Seite, MM, L, R, UNTEN, DUNKEL, GRAU, LINIE, NEON, GRUEN, GRUEN_HELL, BLAU, breite, umbrechen

TITEL = {"bericht": "Bericht", "protokoll": "Protokoll", "konzept": "Konzept"}


def sicher(t):
    """Zeichen, die die Schrift nicht kann, ersetzen statt abbrechen."""
    t = str(t if t is not None else "")
    ersatz = {"≈": "ca.", "→": "->", "✓": "ja", "✔": "ja", "×": "x", "…": "...", "≥": ">=", "≤": "<=", "•": "·", " ": " ", " ": " "}
    for a, b in ersatz.items(): t = t.replace(a, b)
    aus = []
    for z in t:
        try: BB.enc(z); aus.append(z)
        except Exception: aus.append("?")
    return "".join(aus)


def dokument_pdf(art, d, firma, kunde, entwurf):
    seiten = []
    s = Seite(); seiten.append(s)
    BB.briefkopf(s, firma, True)
    st = {"s": s, "y": 0.0}

    def neue_seite():
        n = Seite(); seiten.append(n); BB.briefkopf(n, firma, False); st["s"] = n; st["y"] = 42 * MM

    def platz(h):
        if st["y"] + h > UNTEN: neue_seite()

    # Kopf: Vorzeile mit Punkt, Titel voll + Umriss, rechts Angaben
    y = 46 * MM
    s.kreis(L + 2.2, y - 2.6, 2.3, NEON)
    vor = sicher(("%s · %s" % (d.get("vorzeile") or TITEL[art], kunde.get("firma") or "")).upper())[:80]
    s.text(L + 9, y, vor, 7.2, True, GRUEN, abstand=0.8)
    t1, t2 = sicher(d.get("titel1") or TITEL[art]), sicher(d.get("titel2") or "")
    g = 27
    while g > 15 and max(breite(t1, g, True), breite(t2, g, True)) > 112 * MM: g -= 1
    y += g + 8
    s.text(L, y, t1, g, True)
    if t2:
        y += g * 1.02
        s.umriss(L, y, t2, g, DUNKEL, 0.8)
    if d.get("untertitel"):
        y += 16
        for z in umbrechen(sicher(d["untertitel"]), 9.5, 110 * MM)[:3]: s.text(L, y, z, 9.5, rgb=GRAU); y += 12.5
    # Angaben rechts
    y2 = 44 * MM
    for k, w in d.get("meta") or []:
        if not w: continue
        s.text(145 * MM, y2, sicher(k).upper(), 6.3, True, GRUEN, abstand=0.4); y2 += 11.5
        for z in umbrechen(sicher(w), 9, R - 145 * MM)[:2]: s.text(145 * MM, y2, z, 9); y2 += 11.5
        y2 += 3
    y = max(y, y2) + 14
    if entwurf:
        s.rund(R - 30 * MM, 36 * MM, 30 * MM, 6.5 * MM, 3 * MM, BLAU)
        s.text(R - 15 * MM - breite("VORSCHAU", 7.5, True) / 2, 36 * MM + 4.4 * MM, "VORSCHAU", 7.5, True)
    st["y"] = y

    def titel(t):
        if not t: return
        platz(40)
        s = st["s"]; y = st["y"] + 14
        s.flaeche(L, y - 9.5, 3, 12, NEON)
        s.text(L + 8, y, sicher(t), 12.5, True)
        st["y"] = y + 10

    def absatz(text, g=9.8, rgb=DUNKEL, fett=False, einzug=0, nach=6):
        for zeile in umbrechen(sicher(text), g, R - L - einzug, fett):
            platz(g * 1.5)
            st["s"].text(L + einzug, st["y"] + g * 0.8, zeile, g, fett, rgb); st["y"] += g * 1.45
        st["y"] += nach

    def kennzahlen(werte):
        werte = [w for w in werte if w.get("w") not in (None, "")]
        if not werte: return
        n = min(len(werte), 4); gap = 3.5 * MM; bw = (R - L - gap * (n - 1)) / n; h = 21 * MM
        for start in range(0, len(werte), 4):
            platz(h + 8)
            s = st["s"]; y = st["y"] + 4
            for i, w in enumerate(werte[start:start + 4]):
                x = L + i * (bw + gap)
                neon = w.get("neon")
                s.rund(x, y, bw, h, 3 * MM, NEON if neon else GRUEN_HELL if w.get("hell") else (0.955, 0.962, 0.958))
                s.text(x + 4 * MM, y + 6 * MM, sicher(w.get("t", "")).upper()[:34], 6.2, True, DUNKEL if neon else GRUEN, abstand=0.4)
                gw = 17
                while gw > 9 and breite(sicher(w["w"]), gw, True) > bw - 8 * MM: gw -= 1
                s.text(x + 4 * MM, y + 13.5 * MM, sicher(w["w"]), gw, True)
                if w.get("s"): s.text(x + 4 * MM, y + 18 * MM, sicher(w["s"])[:44], 7, rgb=DUNKEL if neon else GRAU)
            st["y"] = y + h + 6

    def tabelle(b):
        sp = b.get("spalten") or []
        if not sp: return
        summe_b = sum(float(c.get("b", 1)) for c in sp)
        xs, x = [], L
        for c in sp:
            w = (R - L) * float(c.get("b", 1)) / summe_b; xs.append((x, w)); x += w
        g = 8.6

        def kopf():
            platz(40)
            s = st["s"]; y = st["y"]
            s.rund(L, y, R - L, 17, 5, GRUEN_HELL)
            for (x, w), c in zip(xs, sp):
                t = sicher(c.get("t", "")).upper()
                if c.get("r"): s.text(x + w - 4, y + 11.2, t, 6.4, True, GRUEN, rechts=True, abstand=0.3)
                else: s.text(x + 4, y + 11.2, t, 6.4, True, GRUEN, abstand=0.3)
            st["y"] = y + 22
        kopf()
        zeilen = b.get("zeilen") or []
        for zi, z in enumerate(zeilen):
            zellen = []
            for (x, w), c, v in zip(xs, sp, list(z) + [""] * (len(sp) - len(z))):
                if b.get("balken") is not None and sp.index(c) == b["balken"]:
                    zellen.append(None); continue
                zellen.append(umbrechen(sicher(v), g, w - 8, c.get("f", False))[:6])
            hz = max([len(c) for c in zellen if c is not None] + [1]) * 11 + 7
            if st["y"] + hz > UNTEN - 6: neue_seite(); kopf()
            s = st["s"]; y = st["y"]
            for (x, w), c, zl, v in zip(xs, sp, zellen, list(z) + [""] * (len(sp) - len(z))):
                if zl is None:
                    try: p = max(0.0, min(100.0, float(str(v).replace(",", "."))))
                    except Exception: p = 0.0
                    bw = w - 30
                    s.rund(x + 4, y + 4.5, bw, 5, 2.5, LINIE)
                    if p > 0: s.rund(x + 4, y + 4.5, max(5, bw * p / 100), 5, 2.5, DUNKEL if p >= 50 else GRUEN)
                    s.text(x + w - 4, y + 9.5, "%d %%" % round(p), 7.5, rgb=GRAU, rechts=True)
                    continue
                yy = y + 8.8
                for zeile in zl:
                    if c.get("r"): s.text(x + w - 4, yy, zeile, g, c.get("f", False), rechts=True)
                    else: s.text(x + 4, yy, zeile, g, c.get("f", False) or (sp.index(c) == 0 and b.get("erste_fett", False)))
                    yy += 11
            st["y"] = y + hz
            s.linie(L, st["y"] - 3, R, st["y"] - 3)
        if b.get("summe"):
            platz(22)
            s = st["s"]; y = st["y"] + 1
            s.rund(L, y, R - L, 17, 5, NEON)
            for (x, w), c, v in zip(xs, sp, list(b["summe"]) + [""] * (len(sp) - len(b["summe"]))):
                if not v: continue
                if c.get("r"): s.text(x + w - 4, y + 11.5, sicher(v), 8.8, True, rechts=True)
                else: s.text(x + 4, y + 11.5, sicher(v), 8.8, True)
            st["y"] = y + 22
        st["y"] += 6

    def liste(punkte, nummern=True):
        for i, p in enumerate(punkte, 1):
            t = umbrechen(sicher(p.get("t", "")), 10, R - L - 40 * MM, True)
            u = umbrechen(sicher(p.get("s", "")), 8.8, R - L - (40 if p.get("chip") else 12) * MM) if p.get("s") else []
            h = len(t) * 12.5 + len(u) * 11 + 8
            platz(h)
            s = st["s"]; y = st["y"]
            if nummern:
                s.rund(L, y, 7 * MM, 7 * MM, 2 * MM, DUNKEL)
                nr = str(i); s.text(L + 3.5 * MM - breite(nr, 9, True) / 2, y + 5 * MM, nr, 9, True, NEON)
            else:
                s.kreis(L + 3.5 * MM, y + 3.5 * MM, 1.5 * MM, NEON)
            yy = y + 9
            for z in t: s.text(L + 11 * MM, yy, z, 10, True); yy += 12.5
            for z in u: s.text(L + 11 * MM, yy, z, 8.8, rgb=GRAU); yy += 11
            if p.get("chip"):
                c = sicher(p["chip"]); cw = breite(c, 7, True) + 5 * MM
                s.rund(R - cw, y + 1, cw, 5.5 * MM, 2.75 * MM, NEON if p.get("chipNeon") else GRUEN_HELL)
                s.text(R - cw / 2 - breite(c, 7, True) / 2, y + 4.9 * MM, c, 7, True)
            st["y"] = y + h
        st["y"] += 4

    def kasten(b):
        """Dunkler Kasten, z. B. Nächster Schritt."""
        zl = umbrechen(sicher(b.get("text", "")), 10, R - L - 16 * MM)
        h = 16 + len(zl) * 13.5 + 12
        platz(h + 6)
        s = st["s"]; y = st["y"] + 2
        s.rund(L, y, R - L, h, 4 * MM, DUNKEL)
        s.text(L + 7 * MM, y + 15, sicher(b.get("titel", "")).upper(), 7, True, NEON, abstand=0.6)
        yy = y + 30
        for z in zl: s.text(L + 7 * MM, yy, z, 10, rgb=(0.95, 0.96, 0.95)); yy += 13.5
        st["y"] = y + h + 8

    for b in d.get("bloecke") or []:
        typ = b.get("typ")
        if typ in ("text", "kennzahlen", "tabelle", "liste", "punkte"): titel(b.get("titel"))
        if typ == "text": absatz(b.get("text", ""))
        elif typ == "kennzahlen": kennzahlen(b.get("werte") or [])
        elif typ == "tabelle": tabelle(b)
        elif typ == "liste": liste(b.get("punkte") or [])
        elif typ == "punkte": liste(b.get("punkte") or [], nummern=False)
        elif typ == "kasten": kasten(b)
        elif typ == "notiz": absatz(b.get("text", ""), 8, GRAU)
        elif typ == "umbruch": neue_seite()
    # Schluss
    if d.get("gruss", True):
        platz(60); st["y"] += 6
        absatz("Mit freundlichen Grüßen", 10, nach=4)
        absatz(firma.get("inhaber") or "", 10, fett=True, nach=0)
        absatz(firma.get("firma") or "", 9, GRUEN)
    for i, sei in enumerate(seiten):
        if d.get("hinweis"): sei.text(L, 258.5 * MM, sicher(d["hinweis"]), 6.6, rgb=GRAU)
        BB.fusszeile(sei, firma, i, len(seiten))
    return BB.pdf_bauen(seiten, "%s %s" % (TITEL[art], d.get("nr") or ""), firma.get("firma") or "")


def bauen(d):
    art = d.get("art")
    if art in ("angebot", "rechnung", "storno"):
        return BB.bauen(d)
    if art not in TITEL: return {"ok": False, "fehler": "unbekannte Art: %s" % art}
    firma = dict(d.get("firma") or {})
    pdf = dokument_pdf(art, d.get("dok") or {}, firma, d.get("kunde") or {}, d.get("modus") != "fest")
    with open(d["pdf"], "wb") as f: f.write(pdf)
    return {"ok": True}


if __name__ == "__main__":
    try: antwort = bauen(json.loads(sys.stdin.read()))
    except Exception as e:
        import traceback
        antwort = {"ok": False, "fehler": "%s: %s" % (type(e).__name__, e), "spur": traceback.format_exc()[-600:]}
    sys.stdout.write(json.dumps(antwort, ensure_ascii=False))
