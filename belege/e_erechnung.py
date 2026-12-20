"""Kopie aus 03_Plattform/App/erechnung.py (Stand 06.12.2026). Bewusst kopiert, nicht verknüpft: die Programme bleiben unabhängig.
Änderungen in der Plattform hier von Hand nachziehen."""
"""E-Rechnung im Format XRechnung 3.0 (Syntax UBL 2.1 Invoice) zu jeder Rechnung und Stornorechnung (01.12.2026).

Die XML-Datei geht zusammen mit dem PDF an den Kunden. Das PDF ist die Ansicht für Menschen, die XML-Datei ist die maschinenlesbare
E-Rechnung nach EN 16931. Gebaut nach dem Aufbau der XRechnung-Spezifikation, wie ich sie kenne. Mit dem offiziellen Prüfprogramm
der KoSIT (Koordinierungsstelle für IT-Standards) ist sie NOCH NICHT geprüft (auf dem Mac fehlt dafür Java). Bis dahin: ungeprüft.
Nur Standardbibliothek. Beträge kommen in Cent aus dem Beleg und werden hier nur formatiert, nicht neu gerechnet.
"""
from decimal import Decimal
from xml.sax.saxutils import escape

EINHEIT = {"monat": "MON", "jahr": "ANN", "stück": "H87", "stunde": "HUR", "pauschale": "LS", "lizenz": "C62"}
NS = ('xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" '
      'xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2" '
      'xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"')


def _b(cent): return f"{Decimal(int(cent)) / 100:.2f}"
def _t(x): return escape(str(x if x is not None else ""))


def _menge(m):
    s = format(Decimal(str(m)).normalize(), "f")
    return s


def _steuer(b, einst):
    """Steuerkategorie: S (Normalsatz) oder E (befreit, Kleinunternehmer)."""
    if b.get("kleinunternehmer"):
        return "E", "0", f"<cbc:TaxExemptionReason>{_t(einst.get('kleinunternehmer_text') or 'Kleinunternehmer gemäß § 19 UStG')}</cbc:TaxExemptionReason>"
    return "S", format(Decimal(str(b["ust_satz"])).normalize(), "f"), ""


def _kategorie(kat, satz, grund="", tag="cac:TaxCategory"):
    return f"<{tag}><cbc:ID>{kat}</cbc:ID><cbc:Percent>{satz}</cbc:Percent>{grund}<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></{tag}>"


def xrechnung(b, pos, einst, kaeufer_email="", leitweg_id=""):
    """b: Beleg (festgeschrieben, mit nr, datum, frist, Summen in Cent, empfaenger, bezug_nr); pos: Positionen; einst: Einstellungen."""
    e = b.get("empfaenger") or {}
    kat, satz, grund = _steuer(b, einst)
    storno = b["art"] == "storno"
    zeilen = []
    for p in pos:
        menge = Decimal(str(p["menge"])); preis = abs(int(p["preis_cent"]))
        if storno: menge = -menge                       # Storno: negative Menge, Einzelpreis bleibt positiv (EN 16931 erlaubt keinen negativen Preis)
        vor_rabatt = int((menge * preis).to_integral_value())
        nachlass = vor_rabatt - p["summe"]              # Positionsrabatt in Cent (bei Storno negativ)
        einheit = EINHEIT.get((p.get("einheit") or "").strip().lower(), "C62")
        na = (f"<cac:AllowanceCharge><cbc:ChargeIndicator>false</cbc:ChargeIndicator><cbc:AllowanceChargeReason>Rabatt {_t(p.get('rabatt'))} %</cbc:AllowanceChargeReason>"
              f"<cbc:Amount currencyID=\"EUR\">{_b(nachlass)}</cbc:Amount></cac:AllowanceCharge>") if nachlass else ""
        besch = f"<cbc:Description>{_t(p['beschreibung'])}</cbc:Description>" if p.get("beschreibung") else ""
        zeilen.append(
            f"<cac:InvoiceLine><cbc:ID>{p['pos']}</cbc:ID><cbc:InvoicedQuantity unitCode=\"{einheit}\">{_menge(menge)}</cbc:InvoicedQuantity>"
            f"<cbc:LineExtensionAmount currencyID=\"EUR\">{_b(p['summe'])}</cbc:LineExtensionAmount>{na}"
            f"<cac:Item>{besch}<cbc:Name>{_t(p['bezeichnung'])}</cbc:Name>{_kategorie(kat, satz, '', 'cac:ClassifiedTaxCategory')}</cac:Item>"
            f"<cac:Price><cbc:PriceAmount currencyID=\"EUR\">{_b(preis)}</cbc:PriceAmount></cac:Price></cac:InvoiceLine>")
    rabatt = (f"<cac:AllowanceCharge><cbc:ChargeIndicator>false</cbc:ChargeIndicator><cbc:AllowanceChargeReason>Rabatt</cbc:AllowanceChargeReason>"
              f"<cbc:Amount currencyID=\"EUR\">{_b(b['rabatt'])}</cbc:Amount>{_kategorie(kat, satz)}</cac:AllowanceCharge>") if b.get("rabatt") else ""
    zeitraum = f"<cac:InvoicePeriod><cbc:StartDate>{b['zeitraum_von']}</cbc:StartDate><cbc:EndDate>{b['zeitraum_bis']}</cbc:EndDate></cac:InvoicePeriod>" if b.get("zeitraum_von") and b.get("zeitraum_bis") else ""
    bezug = f"<cac:BillingReference><cac:InvoiceDocumentReference><cbc:ID>{_t(b.get('bezug_nr'))}</cbc:ID></cac:InvoiceDocumentReference></cac:BillingReference>" if storno and b.get("bezug_nr") else ""
    steuer_id = (f"<cac:PartyTaxScheme><cbc:CompanyID>{_t(einst['ustid'])}</cbc:CompanyID><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>" if einst.get("ustid") else "") + \
               (f"<cac:PartyTaxScheme><cbc:CompanyID>{_t(einst['steuernr'])}</cbc:CompanyID><cac:TaxScheme><cbc:ID>FC</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>" if einst.get("steuernr") else "")
    plz_ort = (einst.get("absender_ort") or "").split(" ", 1)
    verk_mail = einst.get("absender_email")
    kauf_mail = kaeufer_email or b.get("an_email") or verk_mail
    faellig = f"<cbc:DueDate>{b['frist']}</cbc:DueDate>" if b.get("frist") and not storno else ""
    zahlung = (f"<cac:PaymentMeans><cbc:PaymentMeansCode>58</cbc:PaymentMeansCode><cbc:PaymentID>{_t(b['nr'])}</cbc:PaymentID>"
               f"<cac:PayeeFinancialAccount><cbc:ID>{_t((einst.get('bank_iban') or '').replace(' ', ''))}</cbc:ID><cbc:Name>{_t(einst.get('bank_inhaber') or einst.get('firma'))}</cbc:Name>"
               + (f"<cac:FinancialInstitutionBranch><cbc:ID>{_t(einst['bank_bic'])}</cbc:ID></cac:FinancialInstitutionBranch>" if einst.get("bank_bic") else "")
               + "</cac:PayeeFinancialAccount></cac:PaymentMeans>") if einst.get("bank_iban") and not storno else \
              (f"<cac:PaymentMeans><cbc:PaymentMeansCode>1</cbc:PaymentMeansCode><cbc:PaymentID>{_t(b['nr'])}</cbc:PaymentID></cac:PaymentMeans>" if storno else "")   # BR-DE-1 (KoSIT 06.12.2026)
    bedingung = f"<cac:PaymentTerms><cbc:Note>Zahlbar ohne Abzug bis {b['frist'][8:10]}.{b['frist'][5:7]}.{b['frist'][:4]}</cbc:Note></cac:PaymentTerms>" if b.get("frist") and not storno else ""
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<Invoice {NS}>'
        "<cbc:CustomizationID>urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0</cbc:CustomizationID>"
        "<cbc:ProfileID>urn:fdc:peppol.eu:2017:poacc:billing:01:1.0</cbc:ProfileID>"
        f"<cbc:ID>{_t(b['nr'])}</cbc:ID><cbc:IssueDate>{b['datum']}</cbc:IssueDate>{faellig}"
        f"<cbc:InvoiceTypeCode>{'384' if storno else '380'}</cbc:InvoiceTypeCode>"
        + (f"<cbc:Note>{_t(b.get('betreff'))}</cbc:Note>" if b.get("betreff") else "")
        + f"<cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode><cbc:BuyerReference>{_t(leitweg_id or e.get('kundennr') or b['nr'])}</cbc:BuyerReference>"
        f"{zeitraum}{bezug}"
        "<cac:AccountingSupplierParty><cac:Party>"
        f"<cbc:EndpointID schemeID=\"EM\">{_t(verk_mail)}</cbc:EndpointID><cac:PartyName><cbc:Name>{_t(einst.get('firma'))}</cbc:Name></cac:PartyName>"
        f"<cac:PostalAddress><cbc:StreetName>{_t(einst.get('absender_strasse'))}</cbc:StreetName><cbc:CityName>{_t(plz_ort[1] if len(plz_ort) > 1 else plz_ort[0])}</cbc:CityName>"
        f"<cbc:PostalZone>{_t(plz_ort[0] if len(plz_ort) > 1 else '')}</cbc:PostalZone><cac:Country><cbc:IdentificationCode>DE</cbc:IdentificationCode></cac:Country></cac:PostalAddress>"
        f"{steuer_id}<cac:PartyLegalEntity><cbc:RegistrationName>{_t(einst.get('firma'))}</cbc:RegistrationName></cac:PartyLegalEntity>"
        f"<cac:Contact><cbc:Name>{_t(einst.get('absender_name'))}</cbc:Name><cbc:Telephone>{_t(einst.get('absender_telefon'))}</cbc:Telephone>"
        f"<cbc:ElectronicMail>{_t(verk_mail)}</cbc:ElectronicMail></cac:Contact></cac:Party></cac:AccountingSupplierParty>"
        "<cac:AccountingCustomerParty><cac:Party>"
        f"<cbc:EndpointID schemeID=\"EM\">{_t(kauf_mail)}</cbc:EndpointID>"
        + (f"<cac:PartyIdentification><cbc:ID>{_t(e['kundennr'])}</cbc:ID></cac:PartyIdentification>" if e.get("kundennr") else "")
        + f"<cac:PartyName><cbc:Name>{_t(e.get('name'))}</cbc:Name></cac:PartyName>"
        f"<cac:PostalAddress><cbc:StreetName>{_t(e.get('strasse'))}</cbc:StreetName><cbc:CityName>{_t(e.get('ort'))}</cbc:CityName><cbc:PostalZone>{_t(e.get('plz'))}</cbc:PostalZone>"
        "<cac:Country><cbc:IdentificationCode>DE</cbc:IdentificationCode></cac:Country></cac:PostalAddress>"
        f"<cac:PartyLegalEntity><cbc:RegistrationName>{_t(e.get('name'))}</cbc:RegistrationName></cac:PartyLegalEntity></cac:Party></cac:AccountingCustomerParty>"
        + (f"<cac:Delivery><cbc:ActualDeliveryDate>{b['leistungsdatum']}</cbc:ActualDeliveryDate></cac:Delivery>" if b.get("leistungsdatum") else "")
        + f"{zahlung}{bedingung}{rabatt}"
        f"<cac:TaxTotal><cbc:TaxAmount currencyID=\"EUR\">{_b(b['ust'])}</cbc:TaxAmount><cac:TaxSubtotal>"
        f"<cbc:TaxableAmount currencyID=\"EUR\">{_b(b['netto'])}</cbc:TaxableAmount><cbc:TaxAmount currencyID=\"EUR\">{_b(b['ust'])}</cbc:TaxAmount>{_kategorie(kat, satz, grund)}</cac:TaxSubtotal></cac:TaxTotal>"
        f"<cac:LegalMonetaryTotal><cbc:LineExtensionAmount currencyID=\"EUR\">{_b(b['summe_pos'])}</cbc:LineExtensionAmount>"
        f"<cbc:TaxExclusiveAmount currencyID=\"EUR\">{_b(b['netto'])}</cbc:TaxExclusiveAmount><cbc:TaxInclusiveAmount currencyID=\"EUR\">{_b(b['brutto'])}</cbc:TaxInclusiveAmount>"
        + (f"<cbc:AllowanceTotalAmount currencyID=\"EUR\">{_b(b['rabatt'])}</cbc:AllowanceTotalAmount>" if b.get("rabatt") else "")
        + f"<cbc:PayableAmount currencyID=\"EUR\">{_b(b['brutto'])}</cbc:PayableAmount></cac:LegalMonetaryTotal>"
        + "".join(zeilen) + "</Invoice>\n").encode("utf-8")
