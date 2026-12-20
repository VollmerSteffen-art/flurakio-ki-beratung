"""Briefpapier der freien Flurakio Buchhaltung: Angebote, Rechnungen und Berichte mit den Firmendaten des Nutzers.
Freie Fassung (20.12.2026): kein Flurakio-Logo, kein Schriftzug, Farben Himmelblau/Navy.

VORLAGE liegt in 05_Design_und_Marke/Briefpapier/. Nur dort ändern, danach verteilen.sh laufen lassen.
Freie Fassung: eigenständige Kopie.


Aufruf durch das Programm: JSON auf stdin, Antwort als JSON auf stdout.
  {"modus": "vorschau"|"fest", "art": "angebot"|"rechnung"|"storno", "beleg": {...}, "firma": {...}, "kunde": {...},
   "pdf": "/Pfad/Datei.pdf", "xml": "/Pfad/Datei.xml" oder ""}
Rechnung und Storno: PDF/A-3 mit eingebetteter E-Rechnung (ZUGFeRD/Factur-X, Profil EN 16931, Datei factur-x.xml).
Hat der Kunde eine Leitweg-ID (Behörde), entsteht zusätzlich die XRechnung als eigene XML-Datei.
Angebot: PDF/A-3 ohne XML (ein Angebot ist keine Rechnung). "art": "bericht" baut Berichte mit Diagrammen (bericht.py).
Die E-Rechnungs-Bausteine (e_pdfa, e_zugferd, e_erechnung, schriften) sind Kopien aus 15_Buchhaltung/App (Stand 18.12.2026).
Am 18.12.2026 mit Mustang-CLI 2.27.0 geprüft (Testdaten, CRM-Stand vor dem Bild-Logo): PDF/A-3b und EN 16931 gültig.
Design (Stand 18.12.2026 abends): Weiß, Schwarz, Grün (Neon #B8FF2C als Fläche, #4E9A00 als Schriftgrün), wenig Hellblau (#8FD3FF),
Überschrift als Umriss wie flurakio.de, freie Fassung ohne Schriftzug. Nur Standardbibliothek, läuft mit /usr/bin/python3 (3.9).
"""
import datetime as dt, hashlib, json, math, os, sys, zlib
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # das Programm startet Python mit -I (isoliert)

import e_pdfa as pdfa
import e_zugferd as ZF
import e_erechnung as ER

B, H = 595.28, 841.89
MM = 72 / 25.4
DUNKEL = (0.043, 0.051, 0.047)       # #0B0D0C fast Schwarz (Schrift)
GRAU = (0.36, 0.40, 0.47)
LINIE = (0.86, 0.88, 0.90)
NEON = (0.220, 0.714, 1.0)           # #38B6FF Himmelblau (Akzentfläche)
GRUEN = (0.043, 0.122, 0.294)        # #0B1F4B Navy (Schrift)
GRUEN_HELL = (0.910, 0.965, 1.0)     # #E8F6FF helle Fläche
BLAU = (0.561, 0.827, 1.0)           # #8FD3FF Hellblau, nur kleine Akzente
BLASS = (0.905, 0.915, 0.93)         # Schriftzug unten
BLASS_GRUEN = (0.925, 0.985, 0.80)
BLASS_BLAU = (0.90, 0.955, 1.0)
L, R = 25 * MM, 190 * MM
UNTEN = 252 * MM
TITEL = {"angebot": "Angebot", "rechnung": "Rechnung", "storno": "Stornorechnung"}
def _logo_laden():
    """logo_briefpapier.bin: Länge+JSON(w,h), Länge+zlib(RGB), zlib(Alpha). Gebaut aus logo_briefpapier.svg (18.12.2026)."""
    b = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo_briefpapier.bin"), "rb").read()
    n = int.from_bytes(b[:4], "big"); kopf = json.loads(b[4:4 + n]); i = 4 + n
    m = int.from_bytes(b[i:i + 4], "big"); kopf["rgb"] = b[i + 4:i + 4 + m]; kopf["alpha"] = b[i + 4 + m:]
    return kopf


LOGO = _logo_laden()
MARKE = ""
ZUSATZ = ""
# Fußzeile: Name auf zwei Zeilen, sonst läuft er in die zweite Spalte (Name seit 18.12.2026 länger)
MARKE_ZEILEN = ("", "")


# ---------------------------------------------------------------- Rechnen
def cent(d): return int(Decimal(d).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def zahl(t, name):
    try: return Decimal(str(t if t not in (None, "") else "0").replace(" ", "").replace(",", "."))
    except Exception: raise ValueError(name + ": keine gültige Zahl")


def summen(positionen, ust_satz, klein, storno=False):
    """Wie die Buchhaltung: je Position kaufmännisch auf Cent gerundet, dann netto, Umsatzsteuer, brutto. Ein Steuersatz je Beleg."""
    aus = []
    for p in positionen:
        if not str(p.get("bez") or "").strip() and not p.get("preis"): continue
        m, pr = zahl(p.get("menge") or "1", "Menge"), zahl(p.get("preis"), "Preis")
        s = cent(m * pr * 100)
        aus.append({"pos": len(aus) + 1, "bezeichnung": str(p.get("bez") or "").strip(), "beschreibung": str(p.get("besch") or "").strip(),
                    "menge": format(m.normalize(), "f") if m == m.to_integral() else str(m), "einheit": str(p.get("einheit") or "Stück").strip(),
                    "preis_cent": cent(pr * 100), "rabatt": "", "summe": -s if storno else s})
    netto = sum(p["summe"] for p in aus)
    satz = Decimal("0") if klein else zahl(ust_satz, "Umsatzsteuersatz")
    ust = cent(Decimal(netto) * satz / 100)
    return aus, netto, ust, netto + ust


def geld(c):
    neg = c < 0; e, r = divmod(abs(int(c)), 100)
    return ("-" if neg else "") + "{:,}".format(e).replace(",", ".") + ",%02d €" % r


def datum(iso): return "%s.%s.%s" % (iso[8:10], iso[5:7], iso[0:4]) if iso and len(iso) >= 10 else ""


def menge_text(m):
    s = str(m).replace(".", ","); return s[:-2] if s.endswith(",0") else s


# ---------------------------------------------------------------- Zeichnen
def enc(t, fett=False): return pdfa.schrift(fett).kodieren(t)
def breite(t, g, fett=False): return pdfa.schrift(fett).breite(t, g)


def umbrechen(text, g, maxb, fett=False):
    out = []
    for absatz in str(text or "").split("\n"):
        zeile = ""
        for wort in absatz.split(" "):
            neu = (zeile + " " + wort) if zeile else wort
            if breite(neu, g, fett) <= maxb or not zeile: zeile = neu
            else: out.append(zeile); zeile = wort
            while breite(zeile, g, fett) > maxb and len(zeile) > 1:
                i = len(zeile)
                while i > 1 and breite(zeile[:i], g, fett) > maxb: i -= 1
                out.append(zeile[:i]); zeile = zeile[i:]
        out.append(zeile)
    return out


def _roh(t, fett):
    return enc(t, fett).replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)").decode("latin-1")


class Seite:
    def __init__(self): self.ops = []

    def text(self, x, y, t, g=9.5, fett=False, rgb=DUNKEL, rechts=False, abstand=0.0):
        if rechts: x -= breite(t, g, fett) + abstand * max(len(t) - 1, 0)
        tc = " %.2f Tc" % abstand if abstand else ""
        self.ops.append("%.3f %.3f %.3f rg BT /%s %.2f Tf%s %.2f %.2f Td (%s) Tj%s ET"
                        % (rgb + ("F2" if fett else "F1", g, tc, x, H - y, _roh(t, fett), " 0 Tc" if abstand else "")))

    def umriss(self, x, y, t, g, rgb=DUNKEL, dicke=0.9, fett=True):
        """Text nur als Kontur (Textmodus 1), wie die Umriss-Überschriften auf flurakio.de."""
        self.ops.append("%.3f %.3f %.3f RG %.2f w 1 j BT 1 Tr /%s %.2f Tf %.2f %.2f Td (%s) Tj 0 Tr ET"
                        % (rgb + (dicke, "F2" if fett else "F1", g, x, H - y, _roh(t, fett))))

    def linie(self, x1, y1, x2, y2, rgb=LINIE, dicke=0.5):
        self.ops.append("%.3f %.3f %.3f RG %.2f w %.2f %.2f m %.2f %.2f l S" % (rgb + (dicke, x1, H - y1, x2, H - y2)))

    def flaeche(self, x, y, w, h, rgb): self.ops.append("%.3f %.3f %.3f rg %.2f %.2f %.2f %.2f re f" % (rgb + (x, H - y - h, w, h)))

    def rund(self, x, y, w, h, r, rgb):
        """Abgerundetes Rechteck (y von oben)."""
        k = 0.5523 * r; x0, y0, x1, y1 = x, H - y - h, x + w, H - y
        self.ops.append("%.3f %.3f %.3f rg %.2f %.2f m %.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c "
                        "%.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f l %.2f %.2f %.2f %.2f %.2f %.2f c f"
                        % (rgb + (x0 + r, y0, x1 - r, y0, x1 - r + k, y0, x1, y0 + r - k, x1, y0 + r, x1, y1 - r, x1, y1 - r + k, x1 - r + k, y1, x1 - r, y1,
                                  x0 + r, y1, x0 + r - k, y1, x0, y1 - r + k, x0, y1 - r, x0, y0 + r, x0, y0 + r - k, x0 + r - k, y0, x0 + r, y0)))

    def kreis(self, cx, cy, r, rgb):
        k = 0.5523 * r; y = H - cy
        self.ops.append("%.3f %.3f %.3f rg %.2f %.2f m %.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f %.2f %.2f %.2f %.2f c %.2f %.2f %.2f %.2f %.2f %.2f c f"
                        % (rgb + (cx + r, y, cx + r, y + k, cx + k, y + r, cx, y + r, cx - k, y + r, cx - r, y + k, cx - r, y,
                                  cx - r, y - k, cx - k, y - r, cx, y - r, cx + k, y - r, cx + r, y - k, cx + r, y)))

    def roh(self, s): self.ops.append(s)
    def bytes(self): return "\n".join(self.ops).encode("latin-1")


def logo(s, x, y, gr):
    """Flurakio-Zeichen wie im Logo: abgerundetes Quadrat, F als Umriss, Punkt. Hier Neon-Grün mit schwarzem F und hellblauem Punkt."""
    f = gr / 100.0
    s.rund(x, y, gr, gr, 26 * f, NEON)
    X = lambda u: x + u * f
    Y = lambda v: H - (y + v * f)
    for breite_, farbe in ((22, DUNKEL), (14, NEON)):
        s.roh("%.3f %.3f %.3f RG %.2f w 0 J 0 j %.2f %.2f m %.2f %.2f l %.2f %.2f l S %.2f %.2f m %.2f %.2f l S"
              % (farbe + (breite_ * f, X(34), Y(80), X(34), Y(30), X(64), Y(30), X(34), Y(55), X(58), Y(55))))
    s.kreis(X(70), y + 72 * f, 9 * f, BLAU)


def schraeg_unten(s):
    """Blasser, schräger Schriftzug unten (wie im Anschreiben): FLURAKIO als Umriss, KI gefüllt, (in der freien Fassung nicht benutzt)."""
    w = math.radians(11)
    c, si = math.cos(w), math.sin(w)
    s.roh("q %.5f %.5f %.5f %.5f %.2f %.2f cm" % (c, si, -si, c, -4 * MM, 10 * MM))
    g = 78
    s.roh("%.3f %.3f %.3f RG 1.6 w 1 j BT 1 Tr /F2 %.2f Tf 0 0 Td (%s) Tj 0 Tr ET" % (BLASS + (g, _roh("FLURA", True))))
    x_ki = breite("FLURA", g, True)
    s.roh("%.3f %.3f %.3f rg BT /F2 %.2f Tf %.2f 0 Td (KI) Tj ET" % (BLASS_GRUEN + (g, x_ki)))
    x_o = x_ki + breite("KI", g, True)
    s.roh("%.3f %.3f %.3f RG 1.6 w BT 1 Tr /F2 %.2f Tf %.2f 0 Td (O) Tj 0 Tr ET" % (BLASS + (g, x_o)))
    # Zusatzzeile so breit wie FLURAKIO: Buchstabenabstand passt sich an die Länge an
    w_wort = x_o + breite("O", g, True) - 4
    gr = 13
    while gr > 8 and breite(ZUSATZ, gr, True) > w_wort: gr -= 0.5
    tc = max(0, (w_wort - breite(ZUSATZ, gr, True)) / max(1, len(ZUSATZ) - 1))
    s.roh("%.3f %.3f %.3f rg BT /F2 %.2f Tf %.2f Tc 4 -26 Td (%s) Tj 0 Tc ET" % (BLASS + (gr, tc, _roh(ZUSATZ, True))))
    s.roh("Q")


def briefkopf(s, firma, erste):
    # Freie Fassung: Firmenname des Nutzers als Briefkopf, kein Logo, kein Schriftzug
    x_wort = L
    if (firma.get("firma") or firma.get("name")): s.text(x_wort, 21.5 * MM, (firma.get("firma") or firma.get("name"))[:60], 15, True, GRUEN)
    if firma.get("inhaber"): s.text(x_wort, 28.6 * MM, "Inhaber " + firma["inhaber"], 7.2, rgb=GRAU)
    ort = " ".join(x for x in (firma.get("plz"), firma.get("ort")) if x)
    yy = 14.2 * MM
    for z in [firma.get("strasse"), ort, firma.get("telefon"), firma.get("email"), firma.get("web")]:
        if z: s.text(R, yy, z, 8, rgb=GRAU, rechts=True); yy += 10.2
    s.flaeche(L, 32.5 * MM, R - L - 14 * MM, 1.1 * MM, NEON)
    s.flaeche(R - 12 * MM, 32.5 * MM, 12 * MM, 1.1 * MM, BLAU)


def fusszeile(s, firma, i, n):
    ort = " ".join(x for x in (firma.get("plz"), firma.get("ort")) if x)
    s.flaeche(L, 263 * MM, R - L, 0.5 * MM, NEON)
    spalten = [
        [(firma.get("firma") or firma.get("name")) or "", ("Inhaber " + firma["inhaber"]) if firma.get("inhaber") else "", firma.get("strasse") or "", ort],
        [("Telefon " + firma["telefon"]) if firma.get("telefon") else "", firma.get("email") or "", firma.get("web") or ""],
        [("Steuernummer " + firma["steuernr"]) if firma.get("steuernr") else "", ("USt-IdNr. " + firma["ustid"]) if firma.get("ustid") else "",
         firma.get("bank_name") or "", ("IBAN " + firma["bank_iban"]) if firma.get("bank_iban") else "", ("BIC " + firma["bank_bic"]) if firma.get("bank_bic") else ""]]
    xs = [L, L + 64 * MM, L + 113 * MM]
    for x, sp in zip(xs, spalten):
        yy = 268 * MM
        for z in sp:
            if z: s.text(x, yy, z, 6.8, x == L and z == sp[0], DUNKEL if (x == L and z == sp[0]) else GRAU); yy += 8.6
    if n > 1: s.text(R, 258.5 * MM, "Seite %d von %d" % (i + 1, n), 7, rgb=GRAU, rechts=True)


def pdf_bauen(seiten, titel, autor, xml=None, jetzt=None):
    objs = {}; n = [1]
    def neu(inhalt):
        objs[n[0]] = inhalt; n[0] += 1; return n[0] - 1
    def platz(): return neu(b"")
    def strom(daten, extra=b""):
        z = zlib.compress(daten, 9)
        return b"<< /Length %d /Filter /FlateDecode %s >>\nstream\n" % (len(z), extra) + z + b"\nendstream"
    katalog = platz(); pages = platz()
    f1 = pdfa.schrift(False).objekte(neu, strom); f2 = pdfa.schrift(True).objekte(neu, strom)
    maske = neu(b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode /Length %d >>\nstream\n"
                % (LOGO["w"], LOGO["h"], len(LOGO["alpha"])) + LOGO["alpha"] + b"\nendstream")
    bild = neu(b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceRGB /BitsPerComponent 8 /SMask %d 0 R /Filter /FlateDecode /Length %d >>\nstream\n"
               % (LOGO["w"], LOGO["h"], maske, len(LOGO["rgb"])) + LOGO["rgb"] + b"\nendstream")
    kinder = []
    for s in seiten:
        c = neu(strom(s.bytes()))
        kinder.append(neu(("<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %s %s] /Group << /S /Transparency /CS /DeviceRGB >> "
                           "/Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> /XObject << /Im1 %d 0 R >> >> /Contents %d 0 R >>" % (pages, B, H, f1, f2, bild, c)).encode("latin-1")))
    objs[pages] = ("<< /Type /Pages /Count %d /Kids [%s] >>" % (len(kinder), " ".join("%d 0 R" % k for k in kinder))).encode("latin-1")
    zp, zx = pdfa.zeitpunkt(jetzt); producer = "Flurakio"
    info = neu(b"<< /Title " + pdfa.pdf_text(titel) + b" /Author " + pdfa.pdf_text(autor) + b" /Producer " + pdfa.pdf_text(producer)
               + b" /CreationDate (" + zp.encode() + b") /ModDate (" + zp.encode() + b") >>")
    meta_x = pdfa.xmp(titel, autor, producer, zx, factur_x=xml is not None)
    meta = neu(b"<< /Type /Metadata /Subtype /XML /Length %d >>\nstream\n" % len(meta_x) + meta_x + b"\nendstream")
    icc = neu(strom(srgb_icc(), b"/N 3"))
    oi = neu(b"<< /Type /OutputIntent /S /GTS_PDFA1 /OutputConditionIdentifier (sRGB) /Info (sRGB) /DestOutputProfile %d 0 R >>" % icc)
    zusatz = b""
    if xml is not None:
        fs = pdfa.anhang_objekte(neu, strom, xml, zp)
        zusatz = b" /AF [%d 0 R] /Names << /EmbeddedFiles << /Names [(%s) %d 0 R] >> >>" % (fs, pdfa.FX_NAME.encode(), fs)
    objs[katalog] = b"<< /Type /Catalog /Pages %d 0 R /Metadata %d 0 R /OutputIntents [%d 0 R]%s >>" % (pages, meta, oi, zusatz)
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"); pos = {}
    for nr in sorted(objs):
        pos[nr] = len(out); out += b"%d 0 obj\n" % nr + objs[nr] + b"\nendobj\n"
    xref = len(out); out += b"xref\n0 %d\n0000000000 65535 f \n" % n[0]
    for nr in range(1, n[0]): out += b"%010d 00000 n \n" % pos[nr]
    ident = hashlib.md5(bytes(out)).hexdigest()
    out += ("trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R /ID [<%s> <%s>] >>\n" % (n[0], katalog, info, ident, ident)).encode("latin-1")
    out += b"startxref\n%d\n%%%%EOF\n" % xref
    return bytes(out)


def srgb_icc():
    """Gleiches kleines sRGB-Profil wie in der Buchhaltung (rechnung_pdf.srgb_icc), hier mitkopiert."""
    import struct
    def s15(v): return struct.pack(">i", int(round(v * 65536)))
    def xyz(x, y, z): return b"XYZ " + b"\0" * 4 + s15(x) + s15(y) + s15(z)
    def desc(t):
        a = t.encode("ascii") + b"\0"
        return b"desc" + b"\0" * 4 + struct.pack(">I", len(a)) + a + b"\0" * 8 + b"\0" * 3 + b"\0" * 67
    tags = [(b"desc", desc("sRGB (Flurakio, Gamma 2.2)")), (b"cprt", b"text" + b"\0" * 4 + b"Kein Copyright, frei verwendbar\0"),
            (b"wtpt", xyz(0.9642, 1.0, 0.8249)), (b"rXYZ", xyz(0.4361, 0.2225, 0.0139)), (b"gXYZ", xyz(0.3851, 0.7169, 0.0971)),
            (b"bXYZ", xyz(0.1431, 0.0606, 0.7141))]
    kurve = b"curv" + b"\0" * 4 + struct.pack(">I", 1) + struct.pack(">H", 0x0233) + b"\0\0"
    tabelle_laenge = 4 + 12 * (len(tags) + 3)
    off = 128 + tabelle_laenge; eintraege = b""; daten = b""
    for sig, d in tags:
        while len(d) % 4: d += b"\0"
        eintraege += sig + struct.pack(">II", off + len(daten), len(d)); daten += d
    k_off = off + len(daten); daten += kurve
    for sig in (b"rTRC", b"gTRC", b"bTRC"): eintraege += sig + struct.pack(">II", k_off, 14)
    groesse = 128 + tabelle_laenge + len(daten)
    kopf = (struct.pack(">I", groesse) + b"\0" * 4 + bytes([2, 0x10, 0, 0]) + b"mntrRGB XYZ " + struct.pack(">6H", 2026, 12, 6, 0, 0, 0)
            + b"acsp" + b"\0" * 4 + b"\0" * 4 + b"\0" * 4 + b"\0" * 4 + b"\0" * 8 + struct.pack(">I", 0) + s15(0.9642) + s15(1.0) + s15(0.8249)
            + b"\0" * 4 + b"\0" * 16 + b"\0" * 28)
    return kopf + struct.pack(">I", len(tags) + 3) + eintraege + daten


# ---------------------------------------------------------------- Beleg
def beleg_pdf(art, b, pos, firma, kunde, xml=None, entwurf=False, hinweis=None, jetzt=None):
    """hinweis: eigener Satz unten über der Fußzeile (z. B. XRechnung-Lesefassung in der Buchhaltung), sonst der ZUGFeRD-Hinweis."""
    seiten = []; s = Seite(); seiten.append(s)
    briefkopf(s, firma, True)
    ort = " ".join(x for x in (firma.get("plz"), firma.get("ort")) if x)
    s.text(L, 44.3 * MM, " · ".join(x for x in (MARKE, firma.get("inhaber"), firma.get("strasse"), ort) if x), 6.2, rgb=GRAU)
    s.linie(L, 45.4 * MM, 110 * MM, 45.4 * MM)
    y = 50.5 * MM + 11
    anschrift = [kunde.get("firma"), kunde.get("zusatz"), kunde.get("ansprech") and ("z. Hd. " + kunde["ansprech"]), kunde.get("strasse"),
                 " ".join(x for x in (kunde.get("plz"), kunde.get("ort")) if x)]
    for z in anschrift:
        if z:
            for teil in umbrechen(z, 11, 85 * MM)[:2]: s.text(L, y, teil, 11); y += 14.6
    nr = b.get("nr") or "Entwurf"
    if art == "angebot":
        paare = [("Angebotsnummer", nr), ("Kundennummer", kunde.get("nr")), ("Datum", datum(b["datum"])), ("Gültig bis", datum(b.get("gueltig")))]
    else:
        zr = "%s – %s" % (datum(b.get("zeitraum_von")), datum(b.get("zeitraum_bis"))) if b.get("zeitraum_von") and b.get("zeitraum_bis") else ""
        paare = [("Rechnungsnummer" if art == "rechnung" else "Stornonummer", nr), ("Kundennummer", kunde.get("nr")), ("Rechnungsdatum", datum(b["datum"])),
                 ("Leistungszeitraum", zr) if zr else ("Leistungsdatum", datum(b.get("leistungsdatum"))),
                 ("Fällig am", datum(b.get("frist"))) if art == "rechnung" else ("Bezug", b.get("bezug_nr"))]
    y2 = 50.5 * MM + 6.5
    for k, w in paare:
        if not w: continue
        s.text(130 * MM, y2, k.upper(), 6.3, True, GRUEN, abstand=0.4); y2 += 12.6
        s.text(130 * MM, y2, w, 9.2); y2 += 14
    y = max(y, y2, 94 * MM) + 6
    # Überschrift wie auf der Webseite: Vorzeile mit Punkt, erster Teil voll, zweiter als Umriss
    s.kreis(L + 2.2, y - 2.6, 2.3, NEON)
    s.text(L + 9, y, ("%s · %s" % (TITEL[art], kunde.get("firma") or "")).upper()[:70], 7.2, True, GRUEN, abstand=0.8); y += 27
    s.text(L, y, TITEL[art] + " ", 25, True)
    s.umriss(L + breite(TITEL[art] + " ", 25, True), y, nr, 25, DUNKEL, 0.8)
    y += 16
    if entwurf:
        s.rund(R - 30 * MM, y - 40, 30 * MM, 6.5 * MM, 3 * MM, BLAU)
        s.text(R - 15 * MM - breite("VORSCHAU", 7.5, True) / 2, y - 40 + 4.4 * MM, "VORSCHAU", 7.5, True)

    def neue_seite():
        nonlocal s
        s = Seite(); seiten.append(s); briefkopf(s, firma, False); return 42 * MM

    def absatz(text, g=10, abstand=6, rgb=DUNKEL, fett=False):
        nonlocal y
        for z in umbrechen(text, g, R - L, fett):
            if y + g > UNTEN: y = neue_seite()
            s.text(L, y + g * 0.8, z, g, fett, rgb); y += g * 1.45
        y += abstand

    if b.get("betreff"): absatz(b["betreff"], 10.5, 4, fett=True)
    if b.get("einleitung"): absatz(b["einleitung"], 10, 8)

    hat_rabatt = any(p.get("rabatt") and str(p["rabatt"]) not in ("0", "0.0", "") for p in pos)
    xs = {"pos": L + 3, "bez": L + 12 * MM, "menge": 121 * MM, "einheit": 123.5 * MM, "preis": 163 * MM, "summe": R - 3}
    if hat_rabatt: xs.update(menge=110 * MM, einheit=112.5 * MM, preis=149 * MM, rabatt=163 * MM)

    def kopf():
        nonlocal y
        s.rund(L, y, R - L, 18, 5, GRUEN_HELL); g = 7.2; yy = y + 11.8
        for k, x, re in (("POS.", "pos", False), ("BEZEICHNUNG", "bez", False), ("MENGE", "menge", True), ("EINHEIT", "einheit", False),
                         ("EINZELPREIS", "preis", True)) + ((("RABATT", "rabatt", True),) if hat_rabatt else ()) + (("GESAMT", "summe", True),):
            s.text(xs[x], yy, k, g, True, GRUEN, rechts=re, abstand=0.3)
        y += 24
    kopf()
    bez_b = (xs["menge"] - 14 * MM) - xs["bez"]
    for p in pos:
        zeilen = umbrechen(p["bezeichnung"], 9.5, bez_b, True)
        unter = umbrechen(p.get("beschreibung") or "", 8.3, bez_b) if p.get("beschreibung") else []
        hoehe = len(zeilen) * 12.5 + len(unter) * 10.8 + 8
        if y + hoehe > UNTEN - 10: y = neue_seite(); kopf()
        yy = y + 9.5
        s.text(xs["pos"], yy, str(p["pos"]), 9.5, rgb=GRAU)
        s.text(xs["menge"], yy, menge_text(p["menge"]), 9.5, rechts=True); s.text(xs["einheit"], yy, p.get("einheit") or "", 9.5)
        s.text(xs["preis"], yy, geld(p["preis_cent"]), 9.5, rechts=True)
        if hat_rabatt and p.get("rabatt") and str(p["rabatt"]) not in ("0", "0.0", ""): s.text(xs["rabatt"], yy, menge_text(p["rabatt"]) + " %", 9.5, rechts=True)
        s.text(xs["summe"], yy, geld(p["summe"]), 9.5, rechts=True)
        for z in zeilen: s.text(xs["bez"], yy, z, 9.5, True); yy += 12.5
        for z in unter: s.text(xs["bez"], yy - 1.5, z, 8.3, rgb=GRAU); yy += 10.8
        y += hoehe; s.linie(L, y - 3, R, y - 3)
    klein = b.get("kleinunternehmer")
    zeilen_s = ([] if klein else [("Summe netto", geld(b["netto"])), ("Umsatzsteuer %s %%" % menge_text(b["ust_satz"]), geld(b["ust"]))])
    if y + len(zeilen_s) * 15 + 40 > UNTEN: y = neue_seite()
    y += 6
    for k, w in zeilen_s:
        s.text(118 * MM, y + 8, k, 9.5); s.text(R - 3, y + 8, w, 9.5, rechts=True); y += 15
    y += 4
    s.rund(115 * MM, y, R - 115 * MM, 24, 6, NEON)
    s.text(118 * MM, y + 15.5, "Gesamtbetrag" if art != "angebot" else "Angebotssumme", 11, True)
    s.text(R - 3, y + 15.5, geld(b["brutto"]), 11.5, True, rechts=True)
    y += 34
    if klein: absatz(firma.get("kleinunternehmer_text") or "Gemäß § 19 UStG wird keine Umsatzsteuer berechnet.", 9, 6, GRAU)
    if art == "rechnung":
        absatz("Bitte überweisen Sie den Gesamtbetrag von %s bis zum %s unter Angabe der Rechnungsnummer %s." % (geld(b["brutto"]), datum(b.get("frist")), nr), 10, 4)
        z1 = " · ".join(x for x in ("Kontoinhaber: " + (firma.get("bank_inhaber") or firma.get("inhaber") or ""), ("IBAN: " + firma["bank_iban"]) if firma.get("bank_iban") else "") if x)
        z2 = " · ".join(x for x in (("BIC: " + firma["bank_bic"]) if firma.get("bank_bic") else "", ("Bank: " + firma["bank_name"]) if firma.get("bank_name") else "") if x)
        absatz("\n".join(x for x in (z1, z2) if x), 9.5, 8)
    elif art == "storno":
        absatz("Diese Stornorechnung hebt die Rechnung %s vollständig auf." % (b.get("bezug_nr") or ""), 10, 8)
    if b.get("schluss"): absatz(b["schluss"], 10, 8)
    absatz("Mit freundlichen Grüßen", 10, 8)
    absatz(firma.get("inhaber") or "", 10, 0, fett=True)
    absatz((firma.get("firma") or firma.get("name")) or "", 9, 6, GRUEN)
    if art != "angebot" and hinweis is None:
        hinweis = ("Vorschau: Beim Festschreiben steckt die E-Rechnung (ZUGFeRD, EN 16931) als factur-x.xml in diesem PDF." if entwurf else
                   "E-Rechnung (ZUGFeRD, Profil EN 16931): Die Rechnungsdaten stecken als factur-x.xml in diesem PDF. Bitte unverändert weitergeben.")
    if hinweis:
        for k, z in enumerate(umbrechen(hinweis, 6.6, R - L - 24 * MM)[:2]): s.text(L, 258.5 * MM - (8 if len(umbrechen(hinweis, 6.6, R - L - 24 * MM)) > 1 and k == 0 else 0), z, 6.6, rgb=GRAU)
    for i, sei in enumerate(seiten): fusszeile(sei, firma, i, len(seiten))
    return pdf_bauen(seiten, "%s %s" % (TITEL[art], nr), MARKE, xml=xml, jetzt=jetzt)


# ---------------------------------------------------------------- Prüfen und bauen
def fehlt(art, b, firma, kunde, pos):
    g = []
    for f, n in (("inhaber", "Inhaber"), ("strasse", "Straße"), ("plz", "Postleitzahl"), ("ort", "Ort"), ("email", "E-Mail")):
        if not firma.get(f): g.append("Eigene Firmendaten: %s fehlt" % n)
    if art != "angebot":
        if not firma.get("steuernr") and not firma.get("ustid"): g.append("Eigene Firmendaten: Steuernummer oder USt-IdNr. fehlt")
        if art == "rechnung" and not firma.get("bank_iban"): g.append("Eigene Firmendaten: IBAN fehlt")
        if not b.get("leistungsdatum") and not (b.get("zeitraum_von") and b.get("zeitraum_bis")): g.append("Leistungsdatum oder Leistungszeitraum fehlt")
        if b.get("zeitraum_von") and b.get("zeitraum_bis") and b["zeitraum_von"] > b["zeitraum_bis"]: g.append("Leistungszeitraum: Beginn liegt nach dem Ende")
    for f, n in (("firma", "Firma"), ("strasse", "Straße und Hausnummer"), ("plz", "Postleitzahl"), ("ort", "Ort")):
        if not kunde.get(f): g.append("Kunde: %s fehlt" % n)
    if not b.get("datum"): g.append("Datum fehlt")
    if not pos: g.append("Keine Position")
    for p in pos:
        if not p["bezeichnung"]: g.append("Position %d: Bezeichnung fehlt" % p["pos"])
        if zahl(p["menge"], "") == 0: g.append("Position %d: Menge ist 0" % p["pos"])
    return g


def bauen(d):
    if d.get("art") == "bericht":   # Wochenbericht, Auswertung usw., siehe bericht.py
        import bericht
        return bericht.bauen(d, sys.modules[__name__])
    art, modus, b0, firma, kunde = d["art"], d["modus"], dict(d["beleg"]), d["firma"], d["kunde"]
    firma = dict(firma)
    storno = art == "storno"
    klein = bool(firma.get("kleinunternehmer"))
    pos, netto, ust, brutto = summen(b0.get("pos") or [], firma.get("ust_satz") or "19", klein, storno)
    g = fehlt(art, b0, firma, kunde, pos)
    if modus == "fest" and g: return {"ok": False, "fehlt": g}
    if art == "rechnung" and not b0.get("frist") and b0.get("datum"):
        b0["frist"] = (dt.date.fromisoformat(b0["datum"]) + dt.timedelta(days=int(firma.get("zahlungsziel") or 14))).isoformat()
    b = dict(b0, art=art, netto=netto, ust=ust, brutto=brutto, summe_pos=netto, rabatt=0, kleinunternehmer=klein,
             ust_satz="0" if klein else str(zahl(firma.get("ust_satz") or "19", "")),
             empfaenger={"name": kunde.get("firma", ""), "zusatz": kunde.get("zusatz", ""), "strasse": kunde.get("strasse", ""),
                         "plz": kunde.get("plz", ""), "ort": kunde.get("ort", ""), "kundennr": kunde.get("nr", "")})
    xml = None; xr = None
    if art != "angebot" and modus == "fest":
        einst = {"firma": MARKE + " - " + (firma.get("inhaber") or ""), "absender_name": firma.get("inhaber") or "", "absender_strasse": firma.get("strasse"),
                 "absender_ort": "%s %s" % (firma.get("plz", ""), firma.get("ort", "")), "absender_telefon": firma.get("telefon"),
                 "absender_email": firma.get("email"), "steuernr": firma.get("steuernr"), "ustid": firma.get("ustid"),
                 "bank_inhaber": firma.get("bank_inhaber") or firma.get("inhaber") or "", "bank_iban": firma.get("bank_iban"), "bank_bic": firma.get("bank_bic"),
                 "kleinunternehmer_text": firma.get("kleinunternehmer_text")}
        xml = ZF.cii(b, pos, einst, kunde.get("email", ""), kunde.get("leitweg", ""))
        if kunde.get("leitweg"): xr = ER.xrechnung(b, pos, einst, kunde.get("email", ""), kunde.get("leitweg", ""))
    pdf = beleg_pdf(art, b, pos, firma, kunde, xml=xml, entwurf=(modus != "fest"))
    if xml is not None and pdfa.eingebettet(pdf) != xml: return {"ok": False, "fehler": "Kontrolle fehlgeschlagen: XML im PDF stimmt nicht. Nichts gespeichert."}
    with open(d["pdf"], "wb") as f: f.write(pdf)
    if xr is not None and d.get("xml"):
        with open(d["xml"], "wb") as f: f.write(xr)
    return {"ok": True, "netto": netto, "ust": ust, "brutto": brutto, "frist": b.get("frist", ""), "fehlt": g,
            "xml": bool(xr is not None and d.get("xml")), "sha256": hashlib.sha256(pdf).hexdigest()}


if __name__ == "__main__":
    try: antwort = bauen(json.loads(sys.stdin.read()))
    except Exception as e: antwort = {"ok": False, "fehler": "%s: %s" % (type(e).__name__, e)}
    sys.stdout.write(json.dumps(antwort, ensure_ascii=False))
