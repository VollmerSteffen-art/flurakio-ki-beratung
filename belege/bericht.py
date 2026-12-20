"""Berichte als PDF auf dem Briefpapier (18.12.2026).

Wird von beleg_bauen.py aufgerufen, wenn "art" = "bericht" ist. Zeichnet mit denselben Bausteinen wie Angebote und Rechnungen
(Briefkopf, Fußzeile, schräger Schriftzug, PDF/A-3 ohne XML). Diagramme (Balken, Linien, Ring) entstehen direkt als PDF-Grafik.

Eingabe d["bericht"]:
  titel, nr (zweiter Teil der Überschrift, als Umriss), vorzeile, empfaenger {firma, zusatz, ansprech, strasse, plz, ort} oder leer,
  angaben [[Name, Wert], ...] (rechte Spalte), einleitung,
  bloecke: Liste in Reihenfolge, je {"typ": "kacheln"|"balken"|"linien"|"ring"|"tabelle"|"text", "titel", "sub", ...}
    kacheln: [{z, l, u, farbe}]            balken/linien: labels [...], reihen [{n, farbe, werte [...]}], prozent (nur linien)
    ring: teile [{n, v, farbe}], mitte      tabelle: kopf [...], zeilen [[...]], breiten [mm...], rechts [Spaltennummern], fett [Spalten]
    text: text
  {"typ": "gruss"}: Schlusssatz und Grüße an dieser Stelle (sonst am Ende). schluss (Text). Farben: blau, blau2, dunkel, neon, gruen, gruen2, grau, grau2, rot.
"""
import math


class Bericht:
    def __init__(self, BB, firma):
        self.BB, self.firma = BB, firma
        self.F = {"blau": BB.BLAU, "blau2": (0.227, 0.627, 0.91), "dunkel": BB.DUNKEL, "neon": BB.NEON, "gruen": BB.GRUEN,
                  "gruen2": (0.494, 0.827, 0.129), "grau": (0.655, 0.69, 0.678), "grau2": (0.231, 0.255, 0.247), "rot": (0.898, 0.282, 0.302)}
        self.seiten = []; self.s = None; self.y = 0
        self.neue_seite(True)

    def farbe(self, n): return self.F.get(n, self.BB.GRAU)

    def neue_seite(self, erste=False):
        self.s = self.BB.Seite(); self.seiten.append(self.s); self.BB.briefkopf(self.s, self.firma, erste); self.y = 42 * self.BB.MM

    def platz(self, h):
        if self.y + h > self.BB.UNTEN: self.neue_seite()

    def absatz(self, text, g=10, abstand=6, rgb=None, fett=False):
        BB = self.BB
        for z in BB.umbrechen(text, g, BB.R - BB.L, fett):
            self.platz(g * 1.45)
            self.s.text(BB.L, self.y + g * 0.8, z, g, fett, rgb or BB.DUNKEL); self.y += g * 1.45
        self.y += abstand

    def ueberschrift(self, titel, sub="", mindest=40):
        BB = self.BB
        if not titel: return
        self.platz(mindest + 30)
        self.y += 8
        self.s.flaeche(BB.L, self.y - 0.5, 1.2 * BB.MM, 12, BB.NEON)
        self.s.text(BB.L + 3 * BB.MM, self.y + 9.5, titel, 11.5, True)
        self.y += 15
        if sub: self.s.text(BB.L + 3 * BB.MM, self.y + 6, sub, 8, rgb=BB.GRAU); self.y += 11
        self.y += 5

    # ------------------------------------------------------------ Bausteine
    def kacheln(self, K):
        BB, MM = self.BB, self.BB.MM
        sp = 4; lu = 3 * MM; kb = (BB.R - BB.L - lu * (sp - 1)) / sp; kh = 20 * MM
        for i in range(0, len(K), sp):
            self.platz(kh + lu)
            for j, k in enumerate(K[i:i + sp]):
                x = BB.L + j * (kb + lu); s = self.s
                s.rund(x, self.y, kb, kh, 3 * MM, (0.962, 0.97, 0.966))
                s.flaeche(x + 3 * MM, self.y, kb - 6 * MM, 0.9 * MM, self.farbe(k.get("farbe")))
                s.text(x + 3.2 * MM, self.y + 9.6 * MM, str(k.get("z", "")), 17, True)
                s.text(x + 3.2 * MM, self.y + 14 * MM, str(k.get("l", ""))[:32], 7.6, True)
                if k.get("u"): s.text(x + 3.2 * MM, self.y + 17.4 * MM, str(k["u"])[:42], 6.5, rgb=BB.GRAU)
            self.y += kh + lu
        self.y += 2

    def legende(self, reihen):
        BB = self.BB; x = BB.L
        for r in reihen:
            self.s.rund(x, self.y + 1, 7, 7, 2, self.farbe(r.get("farbe")))
            self.s.text(x + 11, self.y + 7.6, r.get("n", ""), 8, rgb=BB.GRAU)
            x += 11 + BB.breite(r.get("n", ""), 8) + 16
        self.y += 15

    def _achse(self, x, y, w, h, werte_text, unten=14):
        """Gitterlinien mit Beschriftung links. werte_text: Liste (Anteil 0..1, Text)."""
        BB = self.BB
        for f, t in werte_text:
            yy = y + h - unten - (h - unten - 4) * f
            self.s.linie(x + 24, yy, x + w, yy, (0.9, 0.915, 0.92), 0.4)
            self.s.text(x + 20, yy + 2.6, t, 6.8, rgb=BB.GRAU, rechts=True)

    def _labels(self, labels, xpos, y, h):
        n = len(labels); jedes = max(1, math.ceil(n / 14.0))
        for i, t in enumerate(labels):
            if i % jedes: continue
            bb = self.BB.breite(t, 6.8)
            self.s.text(xpos(i) - bb / 2, y + h - 3, t, 6.8, rgb=self.BB.GRAU)

    def balken(self, labels, reihen, h):
        BB = self.BB; x, y, w = BB.L, self.y, BB.R - BB.L; unten = 14
        mx = max([1] + [v for r in reihen for v in r.get("werte", [])])
        mx = _rund_oben(mx)
        self._achse(x, y, w, h, [(f, _zahl(mx * f)) for f in (0, .25, .5, .75, 1) if abs(mx * f - round(mx * f)) < 1e-9])
        n = max(1, len(labels)); schritt = (w - 28) / n
        bw = min(14.0, (schritt - 4) / max(1, len(reihen)))
        for i in range(n):
            x0 = x + 28 + i * schritt + (schritt - bw * len(reihen)) / 2
            for j, r in enumerate(reihen):
                v = (r.get("werte") or [0] * n)[i] if i < len(r.get("werte") or []) else 0
                hh = (h - unten - 4) * v / mx
                if v: self.s.rund(x0 + j * bw, y + h - unten - max(hh, 1.5), bw - 1.5, max(hh, 1.5), min(2.0, bw / 3), self.farbe(r.get("farbe")))
        self._labels(labels, lambda i: x + 28 + i * schritt + schritt / 2, y, h)
        self.y += h + 6

    def linien(self, labels, reihen, h):
        BB = self.BB; x, y, w = BB.L, self.y, BB.R - BB.L; unten = 14
        self._achse(x, y, w, h, [(f, "%d %%" % (f * 100)) for f in (0, .25, .5, .75, 1)])
        n = len(labels)
        xp = lambda i: x + 30 + ((w - 36) / 2 if n < 2 else i * (w - 36) / (n - 1))
        yp = lambda v: y + h - unten - (h - unten - 4) * max(0.0, min(1.0, v))
        for r in reihen:
            c = self.farbe(r.get("farbe")); pts = []
            for i, v in enumerate(r.get("werte") or []):
                pts.append(None if v is None else (xp(i), yp(v)))
            pfad, an = [], False
            for p in pts:
                if p is None: an = False; continue
                pfad.append("%.2f %.2f %s" % (p[0], BB.H - p[1], "l" if an else "m")); an = True
            if pfad: self.s.roh("%.3f %.3f %.3f RG 1.6 w 1 J 1 j %s S" % (c + (" ".join(pfad),)))
            for p in pts:
                if p: self.s.kreis(p[0], p[1], 2.1, c)
        self._labels(labels, xp, y, h)
        self.y += h + 6

    def ring(self, teile, mitte):
        BB, MM = self.BB, self.BB.MM
        self.platz(46 * MM)
        cx, cy, r = BB.L + 22 * MM, self.y + 21 * MM, 16 * MM
        summe = sum(t.get("v", 0) for t in teile)
        if summe:
            w = -math.pi / 2
            for t in teile:
                if not t.get("v"): continue
                a = 2 * math.pi * t["v"] / summe; n = max(2, int(a / 0.05))
                pkt = ["%.2f %.2f %s" % (cx + r * math.cos(w + a * k / n), BB.H - (cy + r * math.sin(w + a * k / n)), "m" if k == 0 else "l") for k in range(n + 1)]
                self.s.roh("%.3f %.3f %.3f RG %.2f w 0 J %s S" % (self.farbe(t.get("farbe")) + (6.5 * MM, " ".join(pkt))))
                w += a
        else:
            self.s.roh("%.3f %.3f %.3f RG %.2f w %s S" % ((0.92, 0.93, 0.93) + (6.5 * MM, " ".join("%.2f %.2f %s" % (cx + r * math.cos(k / 40 * 2 * math.pi), BB.H - (cy + r * math.sin(k / 40 * 2 * math.pi)), "m" if k == 0 else "l") for k in range(41)))))
        z = str(summe); self.s.text(cx - BB.breite(z, 16, True) / 2, cy + 3, z, 16, True)
        self.s.text(cx - BB.breite(mitte, 6.8) / 2, cy + 12, mitte, 6.8, rgb=BB.GRAU)
        yy = self.y + 7 * MM; teiler = summe or 1
        for t in teile:
            self.s.rund(BB.L + 52 * MM, yy - 7, 7, 7, 2, self.farbe(t.get("farbe")))
            self.s.text(BB.L + 52 * MM + 11, yy, t.get("n", ""), 9)
            self.s.text(BB.L + 130 * MM, yy, str(t.get("v", 0)), 9, True, rechts=True)
            self.s.text(BB.R, yy, ("%.1f" % (100.0 * t.get("v", 0) / teiler)).replace(".", ",") + " %", 9, rgb=BB.GRAU, rechts=True)
            yy += 14
        self.y = max(self.y + 44 * MM, yy) + 4

    def tabelle(self, kopf, zeilen, breiten, rechts=(), fett=(), leer="Keine Einträge."):
        BB, MM = self.BB, self.BB.MM
        gesamt = BB.R - BB.L
        if not breiten: breiten = [gesamt / len(kopf) / MM] * len(kopf)
        f = gesamt / (sum(breiten) * MM); bw = [b * MM * f for b in breiten]
        xs = [BB.L + sum(bw[:i]) for i in range(len(bw))]
        g = 8.4

        def kopfzeile():
            self.s.rund(BB.L, self.y, gesamt, 16, 4, BB.GRUEN_HELL)
            for i, k in enumerate(kopf):
                if i in rechts: self.s.text(xs[i] + bw[i] - 4, self.y + 10.8, k.upper(), 6.6, True, BB.GRUEN, rechts=True, abstand=0.3)
                else: self.s.text(xs[i] + 4, self.y + 10.8, k.upper(), 6.6, True, BB.GRUEN, abstand=0.3)
            self.y += 20
        self.platz(16 + 24); kopfzeile()
        if not zeilen:
            self.s.text(BB.L + 4, self.y + 9, leer, g, rgb=BB.GRAU); self.y += 18; return
        for z in zeilen:
            zellen = [BB.umbrechen(str(z[i] if i < len(z) and z[i] is not None else ""), g, bw[i] - 8, i in fett) for i in range(len(kopf))]
            hh = max(len(c) for c in zellen) * 11 + 6
            if self.y + hh > BB.UNTEN: self.neue_seite(); kopfzeile()
            for i, c in enumerate(zellen):
                for k, t in enumerate(c):
                    if i in rechts: self.s.text(xs[i] + bw[i] - 4, self.y + 8.5 + k * 11, t, g, i in fett, rechts=True)
                    else: self.s.text(xs[i] + 4, self.y + 8.5 + k * 11, t, g, i in fett, BB.DUNKEL if i in fett or i == 0 else BB.DUNKEL)
            self.y += hh; self.s.linie(BB.L, self.y - 2, BB.R, self.y - 2)
        self.y += 6


def _rund_oben(v):
    if v <= 4: return 4
    p = 10 ** int(math.floor(math.log10(v)))
    for m in (1, 2, 2.5, 5, 10):
        if m * p >= v: return m * p
    return 10 * p


def _zahl(v): return ("%d" % v) if abs(v - round(v)) < 1e-9 else ("%.1f" % v).replace(".", ",")


def gruss(W, firma, BB, schluss):
    if schluss: W.y += 4; W.absatz(schluss, 10, 8)
    W.platz(60); W.y += 4
    W.absatz("Mit freundlichen Grüßen", 10, 8)
    W.absatz(firma.get("inhaber") or "", 10, 0, fett=True)
    W.absatz((firma.get("firma") or firma.get("name")) or "", 9, 6, BB.GRUEN)


def bauen(d, BB):
    MM, L, R = BB.MM, BB.L, BB.R
    firma = dict(d.get("firma") or {})
    b = d.get("bericht") or {}
    W = Bericht(BB, firma); s = W.s
    emp = b.get("empfaenger") or {}
    if emp.get("firma"):
        ort = " ".join(x for x in (firma.get("plz"), firma.get("ort")) if x)
        s.text(L, 44.3 * MM, " · ".join(x for x in (BB.MARKE, firma.get("inhaber"), firma.get("strasse"), ort) if x), 6.2, rgb=BB.GRAU)
        s.linie(L, 45.4 * MM, 110 * MM, 45.4 * MM)
        y = 50.5 * MM + 11
        for z in [emp.get("firma"), emp.get("zusatz"), emp.get("ansprech") and ("z. Hd. " + emp["ansprech"]), emp.get("strasse"),
                  " ".join(x for x in (emp.get("plz"), emp.get("ort")) if x)]:
            if z:
                for teil in BB.umbrechen(z, 11, 85 * MM)[:2]: s.text(L, y, teil, 11); y += 14.6
        y2 = 50.5 * MM + 6.5
    else:
        y = 44 * MM; y2 = 44 * MM
    for k, w in b.get("angaben") or []:
        if not w: continue
        s.text(130 * MM, y2, str(k).upper(), 6.3, True, BB.GRUEN, abstand=0.4); y2 += 12.6
        for teil in BB.umbrechen(str(w), 9.2, R - 130 * MM)[:2]: s.text(130 * MM, y2, teil, 9.2); y2 += 12
        y2 += 2
    y = max(y, y2, (94 if emp.get("firma") else 50) * MM) + 6
    s.kreis(L + 2.2, y - 2.6, 2.3, BB.NEON)
    s.text(L + 9, y, str(b.get("vorzeile") or "").upper()[:80], 7.2, True, BB.GRUEN, abstand=0.8); y += 27
    t1 = (b.get("titel") or "Bericht") + " "
    s.text(L, y, t1, 25, True)
    if b.get("nr"): s.umriss(L + BB.breite(t1, 25, True), y, str(b["nr"]), 25, BB.DUNKEL, 0.8)
    W.y = y + 16
    if b.get("einleitung"): W.absatz(b["einleitung"], 10, 6)

    for bl in b.get("bloecke") or []:
        typ = bl.get("typ")
        if typ == "kacheln":
            W.ueberschrift(bl.get("titel", ""), bl.get("sub", ""), 20 * MM); W.kacheln(bl.get("kacheln") or [])
        elif typ in ("balken", "linien"):
            h = (bl.get("hoehe") or 55) * MM
            W.ueberschrift(bl.get("titel", ""), bl.get("sub", ""), h + 15); W.platz(h + 15)
            W.legende(bl.get("reihen") or [])
            (W.balken if typ == "balken" else W.linien)(bl.get("labels") or [], bl.get("reihen") or [], h)
        elif typ == "ring":
            W.ueberschrift(bl.get("titel", ""), bl.get("sub", ""), 44 * MM); W.ring(bl.get("teile") or [], bl.get("mitte") or "Ergebnisse")
        elif typ == "tabelle":
            W.ueberschrift(bl.get("titel", ""), bl.get("sub", ""), 30)
            W.tabelle(bl.get("kopf") or [], bl.get("zeilen") or [], bl.get("breiten") or [], set(bl.get("rechts") or []), set(bl.get("fett") or []), bl.get("leer") or "Keine Einträge.")
        elif typ == "gruss":
            gruss(W, firma, BB, b.get("schluss"))
        elif typ == "text":
            W.ueberschrift(bl.get("titel", ""), bl.get("sub", ""), 20)
            W.absatz(bl.get("text", ""), bl.get("g", 9.5), 6, BB.GRAU if bl.get("grau") else None)
    if not any(bl.get("typ") == "gruss" for bl in b.get("bloecke") or []) and b.get("gruss", True): gruss(W, firma, BB, b.get("schluss"))
    for i, sei in enumerate(W.seiten): BB.fusszeile(sei, firma, i, len(W.seiten))
    pdf = BB.pdf_bauen(W.seiten, "%s %s" % (b.get("titel") or "Bericht", b.get("nr") or ""), BB.MARKE)
    with open(d["pdf"], "wb") as f: f.write(pdf)
    return {"ok": True, "seiten": len(W.seiten)}
