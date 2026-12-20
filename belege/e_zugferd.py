"""Kopie aus 03_Plattform/App/zugferd.py (Stand 06.12.2026). Bewusst kopiert, nicht verknüpft: die Programme bleiben unabhängig.
Änderungen in der Plattform hier von Hand nachziehen."""
"""E-Rechnung als ZUGFeRD / Factur-X, Profil EN 16931 (früher „Comfort“), Syntax UN/CEFACT CII (06.12.2026, Aufgabe ER02).

Die XML-Datei steckt als factur-x.xml im PDF/A-3 der Rechnung (pdfbeleg.py, pdfa.py). Inhaltlich dieselben Angaben wie die XRechnung (erechnung.py),
nur in der anderen Syntax, die ZUGFeRD vorschreibt. Beträge kommen in Cent aus dem Beleg und werden hier nur formatiert, nicht neu gerechnet.
Aufbau nach der Struktur von ZUGFeRD 2.x / Factur-X 1.0, wie ich sie kenne. Mit Mustang oder dem KoSIT-Prüfprogramm NOCH NICHT geprüft (ER04): ungeprüft.
"""
from decimal import Decimal
from xml.sax.saxutils import escape

PROFIL_ID = "urn:cen.eu:en16931:2017"           # Kennung des Profils EN 16931 in ZUGFeRD 2.x / Factur-X
EINHEIT = {"monat": "MON", "jahr": "ANN", "stück": "H87", "stunde": "HUR", "pauschale": "LS", "lizenz": "C62"}
NS = ('xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100" '
      'xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100" '
      'xmlns:qdt="urn:un:unece:uncefact:data:standard:QualifiedDataType:100" '
      'xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100"')


def _b(cent): return f"{Decimal(int(cent)) / 100:.2f}"
def _t(x): return escape(str(x if x is not None else ""))
def _menge(m): return format(Decimal(str(m)).normalize(), "f")
def _d(iso): return f'<udt:DateTimeString format="102">{iso[:10].replace("-", "")}</udt:DateTimeString>'


def _steuer(b, einst):
    if b.get("kleinunternehmer"):
        return "E", "0", einst.get("kleinunternehmer_text") or "Kleinunternehmer gemäß § 19 UStG"
    return "S", format(Decimal(str(b["ust_satz"])).normalize(), "f"), ""


def _plz_ort(text):
    """„12345 Musterstadt“ → ("12345", "Musterstadt")."""
    teile = (text or "").strip().split(" ", 1)
    return (teile[0], teile[1]) if len(teile) > 1 and teile[0].isdigit() else ("", text or "")


def cii(b, pos, einst, kaeufer_email="", leitweg_id=""):
    """b: festgeschriebener Beleg (nr, datum, frist, leistungsdatum, zeitraum, Summen in Cent, empfaenger, bezug_nr); pos: Positionen; einst: Einstellungen."""
    e = b.get("empfaenger") or {}
    kat, satz, grund = _steuer(b, einst)
    storno = b["art"] == "storno"
    zeilen = []
    for p in pos:
        menge = Decimal(str(p["menge"])); preis = abs(int(p["preis_cent"]))
        if storno: menge = -menge                       # Storno: negative Menge, Preis bleibt positiv (wie in der XRechnung)
        vor_rabatt = int((menge * preis).to_integral_value())
        nachlass = vor_rabatt - p["summe"]
        einheit = EINHEIT.get((p.get("einheit") or "").strip().lower(), "C62")
        na = (f"<ram:SpecifiedTradeAllowanceCharge><ram:ChargeIndicator><udt:Indicator>false</udt:Indicator></ram:ChargeIndicator>"
              f"<ram:ActualAmount>{_b(nachlass)}</ram:ActualAmount><ram:Reason>Rabatt {_t(p.get('rabatt'))} %</ram:Reason></ram:SpecifiedTradeAllowanceCharge>") if nachlass else ""
        besch = f"<ram:Description>{_t(p['beschreibung'])}</ram:Description>" if p.get("beschreibung") else ""
        zeilen.append(
            "<ram:IncludedSupplyChainTradeLineItem>"
            f"<ram:AssociatedDocumentLineDocument><ram:LineID>{p['pos']}</ram:LineID></ram:AssociatedDocumentLineDocument>"
            f"<ram:SpecifiedTradeProduct><ram:Name>{_t(p['bezeichnung'])}</ram:Name>{besch}</ram:SpecifiedTradeProduct>"
            f"<ram:SpecifiedLineTradeAgreement><ram:NetPriceProductTradePrice><ram:ChargeAmount>{_b(preis)}</ram:ChargeAmount></ram:NetPriceProductTradePrice></ram:SpecifiedLineTradeAgreement>"
            f"<ram:SpecifiedLineTradeDelivery><ram:BilledQuantity unitCode=\"{einheit}\">{_menge(menge)}</ram:BilledQuantity></ram:SpecifiedLineTradeDelivery>"
            f"<ram:SpecifiedLineTradeSettlement><ram:ApplicableTradeTax><ram:TypeCode>VAT</ram:TypeCode><ram:CategoryCode>{kat}</ram:CategoryCode>"
            f"<ram:RateApplicablePercent>{satz}</ram:RateApplicablePercent></ram:ApplicableTradeTax>{na}"
            f"<ram:SpecifiedTradeSettlementLineMonetarySummation><ram:LineTotalAmount>{_b(p['summe'])}</ram:LineTotalAmount></ram:SpecifiedTradeSettlementLineMonetarySummation>"
            "</ram:SpecifiedLineTradeSettlement></ram:IncludedSupplyChainTradeLineItem>")

    v_plz, v_ort = _plz_ort(einst.get("absender_ort"))
    verk_mail = einst.get("absender_email")
    kauf_mail = kaeufer_email or b.get("an_email") or ""
    steuer_reg = (f"<ram:SpecifiedTaxRegistration><ram:ID schemeID=\"VA\">{_t(einst['ustid'])}</ram:ID></ram:SpecifiedTaxRegistration>" if einst.get("ustid") else "") + \
                 (f"<ram:SpecifiedTaxRegistration><ram:ID schemeID=\"FC\">{_t(einst['steuernr'])}</ram:ID></ram:SpecifiedTaxRegistration>" if einst.get("steuernr") else "")
    verkaeufer = (
        f"<ram:SellerTradeParty><ram:Name>{_t(einst.get('firma'))}</ram:Name>"
        f"<ram:DefinedTradeContact><ram:PersonName>{_t(einst.get('absender_name'))}</ram:PersonName>"
        + (f"<ram:TelephoneUniversalCommunication><ram:CompleteNumber>{_t(einst['absender_telefon'])}</ram:CompleteNumber></ram:TelephoneUniversalCommunication>" if einst.get("absender_telefon") else "")
        + f"<ram:EmailURIUniversalCommunication><ram:URIID>{_t(verk_mail)}</ram:URIID></ram:EmailURIUniversalCommunication></ram:DefinedTradeContact>"
        f"<ram:PostalTradeAddress><ram:PostcodeCode>{_t(v_plz)}</ram:PostcodeCode><ram:LineOne>{_t(einst.get('absender_strasse'))}</ram:LineOne>"
        f"<ram:CityName>{_t(v_ort)}</ram:CityName><ram:CountryID>DE</ram:CountryID></ram:PostalTradeAddress>"
        f"<ram:URIUniversalCommunication><ram:URIID schemeID=\"EM\">{_t(verk_mail)}</ram:URIID></ram:URIUniversalCommunication>"
        f"{steuer_reg}</ram:SellerTradeParty>")
    kaeufer = (
        "<ram:BuyerTradeParty>" + (f"<ram:ID>{_t(e['kundennr'])}</ram:ID>" if e.get("kundennr") else "")
        + f"<ram:Name>{_t(e.get('name'))}</ram:Name>"
        f"<ram:PostalTradeAddress><ram:PostcodeCode>{_t(e.get('plz'))}</ram:PostcodeCode><ram:LineOne>{_t(e.get('strasse'))}</ram:LineOne>"
        + (f"<ram:LineTwo>{_t(e['zusatz'])}</ram:LineTwo>" if e.get("zusatz") else "")
        + f"<ram:CityName>{_t(e.get('ort'))}</ram:CityName><ram:CountryID>DE</ram:CountryID></ram:PostalTradeAddress>"
        + (f"<ram:URIUniversalCommunication><ram:URIID schemeID=\"EM\">{_t(kauf_mail)}</ram:URIID></ram:URIUniversalCommunication>" if kauf_mail else "")
        + "</ram:BuyerTradeParty>")
    referenz = leitweg_id or e.get("kundennr") or ""
    lieferung = (f"<ram:ActualDeliverySupplyChainEvent><ram:OccurrenceDateTime>{_d(b['leistungsdatum'])}</ram:OccurrenceDateTime></ram:ActualDeliverySupplyChainEvent>"
                 if b.get("leistungsdatum") else "")
    if not lieferung:
        # CRM 18.12.2026: kein leeres Pflicht-Element (Warnung PEPPOL-EN16931-R008). Leistungsempfänger = Käufer (BT-70).
        lieferung = f"<ram:ShipToTradeParty><ram:Name>{_t(e.get('name') or '')}</ram:Name></ram:ShipToTradeParty>"
    zahlung = (f"<ram:SpecifiedTradeSettlementPaymentMeans><ram:TypeCode>58</ram:TypeCode>"
               f"<ram:PayeePartyCreditorFinancialAccount><ram:IBANID>{_t((einst.get('bank_iban') or '').replace(' ', ''))}</ram:IBANID>"
               f"<ram:AccountName>{_t(einst.get('bank_inhaber') or einst.get('firma'))}</ram:AccountName></ram:PayeePartyCreditorFinancialAccount>"
               + (f"<ram:PayeeSpecifiedCreditorFinancialInstitution><ram:BICID>{_t(einst['bank_bic'])}</ram:BICID></ram:PayeeSpecifiedCreditorFinancialInstitution>" if einst.get("bank_bic") else "")
               + "</ram:SpecifiedTradeSettlementPaymentMeans>") if einst.get("bank_iban") and not storno else ""
    grund_x = f"<ram:ExemptionReason>{_t(grund)}</ram:ExemptionReason>" if grund else ""
    steuer = (f"<ram:ApplicableTradeTax><ram:CalculatedAmount>{_b(b['ust'])}</ram:CalculatedAmount><ram:TypeCode>VAT</ram:TypeCode>{grund_x}"
              f"<ram:BasisAmount>{_b(b['netto'])}</ram:BasisAmount><ram:CategoryCode>{kat}</ram:CategoryCode>"
              + f"<ram:RateApplicablePercent>{satz}</ram:RateApplicablePercent></ram:ApplicableTradeTax>")
    zeitraum = (f"<ram:BillingSpecifiedPeriod><ram:StartDateTime>{_d(b['zeitraum_von'])}</ram:StartDateTime><ram:EndDateTime>{_d(b['zeitraum_bis'])}</ram:EndDateTime></ram:BillingSpecifiedPeriod>"
                if b.get("zeitraum_von") and b.get("zeitraum_bis") else "")
    rabatt = (f"<ram:SpecifiedTradeAllowanceCharge><ram:ChargeIndicator><udt:Indicator>false</udt:Indicator></ram:ChargeIndicator>"
              f"<ram:ActualAmount>{_b(b['rabatt'])}</ram:ActualAmount><ram:Reason>Rabatt</ram:Reason>"
              f"<ram:CategoryTradeTax><ram:TypeCode>VAT</ram:TypeCode><ram:CategoryCode>{kat}</ram:CategoryCode><ram:RateApplicablePercent>{satz}</ram:RateApplicablePercent></ram:CategoryTradeTax>"
              "</ram:SpecifiedTradeAllowanceCharge>") if b.get("rabatt") else ""
    bedingung = (f"<ram:SpecifiedTradePaymentTerms><ram:Description>Zahlbar ohne Abzug bis {b['frist'][8:10]}.{b['frist'][5:7]}.{b['frist'][:4]}</ram:Description>"
                 f"<ram:DueDateDateTime>{_d(b['frist'])}</ram:DueDateDateTime></ram:SpecifiedTradePaymentTerms>") if b.get("frist") and not storno else ""
    summen = (f"<ram:SpecifiedTradeSettlementHeaderMonetarySummation><ram:LineTotalAmount>{_b(b['summe_pos'])}</ram:LineTotalAmount>"
              + (f"<ram:AllowanceTotalAmount>{_b(b['rabatt'])}</ram:AllowanceTotalAmount>" if b.get("rabatt") else "")
              + f"<ram:TaxBasisTotalAmount>{_b(b['netto'])}</ram:TaxBasisTotalAmount><ram:TaxTotalAmount currencyID=\"EUR\">{_b(b['ust'])}</ram:TaxTotalAmount>"
              f"<ram:GrandTotalAmount>{_b(b['brutto'])}</ram:GrandTotalAmount><ram:DuePayableAmount>{_b(b['brutto'])}</ram:DuePayableAmount>"
              "</ram:SpecifiedTradeSettlementHeaderMonetarySummation>")
    bezug = f"<ram:InvoiceReferencedDocument><ram:IssuerAssignedID>{_t(b.get('bezug_nr'))}</ram:IssuerAssignedID></ram:InvoiceReferencedDocument>" if storno and b.get("bezug_nr") else ""
    notiz = f"<ram:IncludedNote><ram:Content>{_t(b.get('betreff'))}</ram:Content></ram:IncludedNote>" if b.get("betreff") else ""
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rsm:CrossIndustryInvoice {NS}>'
        f"<rsm:ExchangedDocumentContext><ram:GuidelineSpecifiedDocumentContextParameter><ram:ID>{PROFIL_ID}</ram:ID></ram:GuidelineSpecifiedDocumentContextParameter></rsm:ExchangedDocumentContext>"
        f"<rsm:ExchangedDocument><ram:ID>{_t(b['nr'])}</ram:ID><ram:TypeCode>{'384' if storno else '380'}</ram:TypeCode>"
        f"<ram:IssueDateTime>{_d(b['datum'])}</ram:IssueDateTime>{notiz}</rsm:ExchangedDocument>"
        "<rsm:SupplyChainTradeTransaction>" + "".join(zeilen)
        + "<ram:ApplicableHeaderTradeAgreement>" + (f"<ram:BuyerReference>{_t(referenz)}</ram:BuyerReference>" if referenz else "")
        + verkaeufer + kaeufer + "</ram:ApplicableHeaderTradeAgreement>"
        f"<ram:ApplicableHeaderTradeDelivery>{lieferung}</ram:ApplicableHeaderTradeDelivery>"
        f"<ram:ApplicableHeaderTradeSettlement><ram:PaymentReference>{_t(b['nr'])}</ram:PaymentReference><ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>"
        f"{zahlung}{steuer}{zeitraum}{rabatt}{bedingung}{summen}{bezug}</ram:ApplicableHeaderTradeSettlement>"
        "</rsm:SupplyChainTradeTransaction></rsm:CrossIndustryInvoice>\n").encode("utf-8")
