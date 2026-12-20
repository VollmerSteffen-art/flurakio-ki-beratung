"""Kopie aus 03_Plattform/App/pdfa.py (Stand 06.12.2026). Bewusst kopiert, nicht verknüpft: die Programme bleiben unabhängig.
Änderungen in der Plattform hier von Hand nachziehen."""
"""Bausteine für PDF/A-3b-Dateien (nur Standardbibliothek, 06.12.2026, Aufgabe ER02).

PDF/A ist die Archivform von PDF. Für ZUGFeRD verlangt die Norm PDF/A-3, weil nur PDF/A-3 eine eingebettete Datei (die XML-Rechnung) erlaubt.
Was PDF/A-3b hier verlangt und dieses Modul liefert:
- alle Schriften eingebettet: Bitstream Vera (freie Lizenz, siehe schriften/bitstream-vera-license.txt), unverändert als TrueType eingebettet
- Farbprofil als „Output Intent“ (das sRGB-Profil, das schon im Briefpapier steckt)
- XMP-Metadaten (pdfaid:part 3, conformance B), passend zum Info-Wörterbuch
- bei ZUGFeRD: eingebettete Datei factur-x.xml mit AFRelationship und die Factur-X-Angaben im XMP
Mit einem offiziellen Prüfprogramm (veraPDF für PDF/A, Mustang/KoSIT für ZUGFeRD) ist das noch NICHT geprüft (Aufgabe ER04). Bis dahin: ungeprüft.
"""
import datetime as dt, hashlib, os, struct

HIER = os.path.dirname(os.path.abspath(__file__))
SCHRIFTEN = os.path.join(HIER, "schriften")
FX_NAME = "factur-x.xml"          # Dateiname der Rechnungs-XML in ZUGFeRD 2.1 und neuer (Factur-X 1.0)


class Schrift:
    """TrueType-Schrift für einfache Texte mit WinAnsi-Zeichensatz (cp1252): Breiten für den Umbruch, Objekte fürs PDF."""
    def __init__(self, datei, name):
        self.roh = open(os.path.join(SCHRIFTEN, datei), "rb").read(); self.name = name
        t = {}
        for i in range(struct.unpack(">H", self.roh[4:6])[0]):
            tag, _, off, ln = struct.unpack(">4sIII", self.roh[12 + 16 * i:28 + 16 * i]); t[tag.decode("latin-1")] = off
        r = self.roh
        self.upem = struct.unpack(">H", r[t["head"] + 18:t["head"] + 20])[0]
        self.bbox = [int(v * 1000 / self.upem) for v in struct.unpack(">hhhh", r[t["head"] + 36:t["head"] + 44])]
        asc, desc = struct.unpack(">hh", r[t["hhea"] + 4:t["hhea"] + 8]); self.asc, self.desc = int(asc * 1000 / self.upem), int(desc * 1000 / self.upem)
        nmet = struct.unpack(">H", r[t["hhea"] + 34:t["hhea"] + 36])[0]
        adv = [struct.unpack(">H", r[t["hmtx"] + 4 * i:t["hmtx"] + 4 * i + 2])[0] for i in range(nmet)]
        cap = struct.unpack(">h", r[t["OS/2"] + 88:t["OS/2"] + 90])[0] if struct.unpack(">H", r[t["OS/2"]:t["OS/2"] + 2])[0] >= 2 else asc
        self.cap = int(cap * 1000 / self.upem)
        uni = self._cmap(r, t["cmap"])
        self.breiten, self.fehlt = {}, set()
        for b in range(32, 256):
            try: u = ord(bytes([b]).decode("cp1252"))
            except UnicodeDecodeError: u = None
            g = uni.get(u) if u is not None else None
            if not g: self.fehlt.add(b); g = 0
            self.breiten[b] = int(round(adv[min(g, nmet - 1)] * 1000 / self.upem))

    @staticmethod
    def _cmap(r, off):
        """Unicode → Glyphe aus der Tabelle (3,1) Format 4."""
        for i in range(struct.unpack(">H", r[off + 2:off + 4])[0]):
            p, e, o = struct.unpack(">HHI", r[off + 4 + 8 * i:off + 12 + 8 * i])
            if (p, e) == (3, 1) and struct.unpack(">H", r[off + o:off + o + 2])[0] == 4:
                s = off + o; n = struct.unpack(">H", r[s + 6:s + 8])[0] // 2
                ende = struct.unpack(">%dH" % n, r[s + 14:s + 14 + 2 * n]); a = s + 16 + 2 * n
                anf = struct.unpack(">%dH" % n, r[a:a + 2 * n]); dl = struct.unpack(">%dh" % n, r[a + 2 * n:a + 4 * n])
                ro_off = a + 4 * n; ro = struct.unpack(">%dH" % n, r[ro_off:ro_off + 2 * n]); m = {}
                for k in range(n):
                    for c in range(anf[k], ende[k] + 1):
                        if c == 0xFFFF: continue
                        if ro[k] == 0: g = (c + dl[k]) & 0xFFFF
                        else:
                            p2 = ro_off + 2 * k + ro[k] + 2 * (c - anf[k]); g = struct.unpack(">H", r[p2:p2 + 2])[0]
                            if g: g = (g + dl[k]) & 0xFFFF
                        if g: m[c] = g
                return m
        raise ValueError("Schrift ohne Unicode-Tabelle")

    def kodieren(self, text):
        """Text → cp1252-Bytes; Zeichen, die es in der Schrift nicht gibt, werden ersetzt (PDF/A verbietet fehlende Glyphen)."""
        t = str(text).replace("‑", "-").replace("\u00a0", " ").replace("\u202f", " ")
        b = t.encode("cp1252", "replace")
        return bytes(x if x not in self.fehlt else (45 if x in (150, 151) else 63) for x in b)

    def breite(self, text, groesse):
        return sum(self.breiten.get(x, 600) for x in self.kodieren(text)) * groesse / 1000

    def objekte(self, neu, strom):
        """Legt FontFile2, FontDescriptor und Font an (neu: Funktion, die ein Objekt anlegt und die Nummer liefert). Gibt die Font-Nummer zurück."""
        ff = neu(strom(self.roh, b"/Length1 %d" % len(self.roh)))
        fd = neu(("<< /Type /FontDescriptor /FontName /%s /Flags 32 /FontBBox [%d %d %d %d] /ItalicAngle 0 /Ascent %d /Descent %d /CapHeight %d /StemV 80 /FontFile2 %d 0 R >>"
                  % (self.name, *self.bbox, self.asc, self.desc, self.cap, ff)).encode())
        w = " ".join(str(self.breiten[b]) for b in range(32, 256))
        return neu(("<< /Type /Font /Subtype /TrueType /BaseFont /%s /FirstChar 32 /LastChar 255 /Widths [%s] /Encoding /WinAnsiEncoding /FontDescriptor %d 0 R >>"
                    % (self.name, w, fd)).encode())


_S = {}
def schrift(fett=False):
    k = "fett" if fett else "normal"
    if k not in _S: _S[k] = Schrift("VeraBd.ttf", "BitstreamVeraSans-Bold") if fett else Schrift("Vera.ttf", "BitstreamVeraSans-Roman")
    return _S[k]


def pdf_text(s):
    """Text für ein PDF-Textobjekt (Klammer-Schreibweise, Info-Wörterbuch): UTF-16 mit BOM, damit Umlaute sicher ankommen."""
    roh = b"\xfe\xff" + str(s).encode("utf-16-be")
    return b"(" + roh.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)").replace(b"\r", b"\\r") + b")"


def zeitpunkt(jetzt=None):
    """Gleicher Zeitpunkt in beiden Schreibweisen (Info-Wörterbuch und XMP müssen übereinstimmen)."""
    jetzt = (jetzt or dt.datetime.now().astimezone()).replace(microsecond=0)
    if jetzt.tzinfo is None: jetzt = jetzt.astimezone()
    off = jetzt.utcoffset() or dt.timedelta(0); m = int(off.total_seconds() // 60); vz = "+" if m >= 0 else "-"; m = abs(m)
    pdf = jetzt.strftime("D:%Y%m%d%H%M%S") + f"{vz}{m // 60:02d}'{m % 60:02d}'"
    xmp = jetzt.strftime("%Y-%m-%dT%H:%M:%S") + f"{vz}{m // 60:02d}:{m % 60:02d}"
    return pdf, xmp


def _x(s): return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def xmp(titel, autor, producer, zeit_xmp, factur_x=False, profil="EN 16931"):
    fx_schema = f"""
   <rdf:Description rdf:about="" xmlns:pdfaExtension="http://www.aiim.org/pdfa/ns/extension/" xmlns:pdfaSchema="http://www.aiim.org/pdfa/ns/schema#" xmlns:pdfaProperty="http://www.aiim.org/pdfa/ns/property#">
    <pdfaExtension:schemas><rdf:Bag><rdf:li rdf:parseType="Resource">
     <pdfaSchema:schema>Factur-X PDFA Extension Schema</pdfaSchema:schema>
     <pdfaSchema:namespaceURI>urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#</pdfaSchema:namespaceURI>
     <pdfaSchema:prefix>fx</pdfaSchema:prefix>
     <pdfaSchema:property><rdf:Seq>
      <rdf:li rdf:parseType="Resource"><pdfaProperty:name>DocumentFileName</pdfaProperty:name><pdfaProperty:valueType>Text</pdfaProperty:valueType><pdfaProperty:category>external</pdfaProperty:category><pdfaProperty:description>The name of the embedded XML document</pdfaProperty:description></rdf:li>
      <rdf:li rdf:parseType="Resource"><pdfaProperty:name>DocumentType</pdfaProperty:name><pdfaProperty:valueType>Text</pdfaProperty:valueType><pdfaProperty:category>external</pdfaProperty:category><pdfaProperty:description>The type of the hybrid document in capital letters, e.g. INVOICE or ORDER</pdfaProperty:description></rdf:li>
      <rdf:li rdf:parseType="Resource"><pdfaProperty:name>Version</pdfaProperty:name><pdfaProperty:valueType>Text</pdfaProperty:valueType><pdfaProperty:category>external</pdfaProperty:category><pdfaProperty:description>The actual version of the standard applying to the embedded XML document</pdfaProperty:description></rdf:li>
      <rdf:li rdf:parseType="Resource"><pdfaProperty:name>ConformanceLevel</pdfaProperty:name><pdfaProperty:valueType>Text</pdfaProperty:valueType><pdfaProperty:category>external</pdfaProperty:category><pdfaProperty:description>The conformance level of the embedded XML document</pdfaProperty:description></rdf:li>
     </rdf:Seq></pdfaSchema:property>
    </rdf:li></rdf:Bag></pdfaExtension:schemas>
   </rdf:Description>
   <rdf:Description rdf:about="" xmlns:fx="urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#">
    <fx:DocumentType>INVOICE</fx:DocumentType><fx:DocumentFileName>{FX_NAME}</fx:DocumentFileName><fx:Version>1.0</fx:Version><fx:ConformanceLevel>{profil}</fx:ConformanceLevel>
   </rdf:Description>""" if factur_x else ""
    return f"""<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
   <rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/"><pdfaid:part>3</pdfaid:part><pdfaid:conformance>B</pdfaid:conformance></rdf:Description>
   <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title><rdf:Alt><rdf:li xml:lang="x-default">{_x(titel)}</rdf:li></rdf:Alt></dc:title>
    <dc:creator><rdf:Seq><rdf:li>{_x(autor)}</rdf:li></rdf:Seq></dc:creator>
   </rdf:Description>
   <rdf:Description rdf:about="" xmlns:pdf="http://ns.adobe.com/pdf/1.3/"><pdf:Producer>{_x(producer)}</pdf:Producer></rdf:Description>
   <rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/"><xmp:CreateDate>{zeit_xmp}</xmp:CreateDate><xmp:ModifyDate>{zeit_xmp}</xmp:ModifyDate><xmp:MetadataDate>{zeit_xmp}</xmp:MetadataDate></rdf:Description>{fx_schema}
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>""".encode("utf-8")


def anhang_objekte(neu, strom_roh, xml, zeit_pdf, beschreibung="Factur-X/ZUGFeRD-Rechnung"):
    """Eingebettete Datei factur-x.xml. Gibt die Nummer der Dateibeschreibung (Filespec) zurück."""
    ef = neu(strom_roh(xml, b"/Type /EmbeddedFile /Subtype /text#2Fxml /Params << /Size %d /ModDate (%s) /CheckSum <%s> >>"
                       % (len(xml), zeit_pdf.encode(), hashlib.md5(xml).hexdigest().encode())))
    return neu(b"<< /Type /Filespec /F (" + FX_NAME.encode() + b") /UF " + pdf_text(FX_NAME) + b" /Desc " + pdf_text(beschreibung)
               + b" /AFRelationship /Alternative /EF << /F %d 0 R /UF %d 0 R >> >>" % (ef, ef))


def eingebettet(pdf):
    """Liest die eingebettete factur-x.xml wieder aus einem PDF (für Tests und die Kontrolle nach dem Bauen). None, wenn keine da ist."""
    import re, zlib
    t = pdf.decode("latin-1")
    m = re.search(r"/Type /Filespec /F \(" + re.escape(FX_NAME) + r"\).*?/EF << /F (\d+) 0 R", t, re.S)
    if not m: return None
    o = re.search(r"\b%s 0 obj\s*<<(.*?)>>\s*stream\r?\n" % m.group(1), t, re.S)
    ln = int(re.search(r"/Length (\d+)", o.group(1)).group(1)); roh = pdf[o.end():o.end() + ln]
    return zlib.decompress(roh) if "/FlateDecode" in o.group(1) else roh
