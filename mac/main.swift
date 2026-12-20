// Flurakio KI-Beratung: Programmfenster für den Mac. Freie Fassung, MIT-Lizenz, ohne PIN.
// Zeigt die Oberfläche aus Resources/web in einem WebKit-Fenster und erledigt, was der Browser nicht darf:
// Daten in den Ordner ~/Flurakio KI-Beratung schreiben,
// PDFs bauen (Resources/belege/dokument_bauen.py), PDFs in einer eigenen Ansicht zeigen
// (Speichern, Herunterladen, Per Mail, Drucken) und Mails mit Anhang in Apple Mail öffnen.
import Cocoa
import WebKit
import PDFKit

let TITEL = "Flurakio KI-Beratung"

func ordner() -> URL {
    // Alle Daten im sichtbaren Ordner „Flurakio KI-Beratung“ im Benutzerordner
    let o = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Flurakio KI-Beratung")
    try? FileManager.default.createDirectory(at: o, withIntermediateDirectories: true)
    return o
}
func datenDatei() -> URL { ordner().appendingPathComponent("KI_Beratung_Daten.json") }

func pythonPfad() -> String? {
    // Python liegt im Programm (Resources/python/<Prozessor>), ein Mac hat ohne Entwicklerwerkzeuge keins
    #if arch(arm64)
    let arch = "arm64"
    #else
    let arch = "x86_64"
    #endif
    let p = Bundle.main.resourceURL!.appendingPathComponent("python/\(arch)/bin/python3").path
    return FileManager.default.isExecutableFile(atPath: p) ? p : nil
}

func sauber(_ s: String) -> String {
    let erlaubt = CharacterSet.alphanumerics.union(CharacterSet(charactersIn: "-_"))
    let t = s.replacingOccurrences(of: " ", with: "_").unicodeScalars.map { erlaubt.contains($0) ? String($0) : "" }.joined()
    return String(t.prefix(60))
}

/// Relativer Pfad innerhalb des Programmordners, ohne „..“. Sonst nil.
func sichererPfad(_ rel: String, in o: URL = ordner()) -> URL? {
    if rel.isEmpty || rel.hasPrefix("/") || rel.split(separator: "/").contains("..") { return nil }
    let u = o.appendingPathComponent(rel).standardizedFileURL
    return u.path.hasPrefix(o.standardizedFileURL.path + "/") ? u : nil
}

func relativ(_ u: URL) -> String {
    let o = ordner().standardizedFileURL.path + "/"
    let p = u.standardizedFileURL.path
    return p.hasPrefix(o) ? String(p.dropFirst(o.count)) : p
}

func mailOeffnen(an: String, betreff: String, text: String, dateien: [URL]) -> Bool {
    var items: [Any] = [text]; items.append(contentsOf: dateien)
    if let dienst = NSSharingService(named: .composeEmail), dienst.canPerform(withItems: items) {
        if !an.isEmpty { dienst.recipients = an.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) } }
        dienst.subject = betreff
        dienst.perform(withItems: items)
        return true
    }
    // Ersatz: mailto ohne Anhang, Anhang im Finder zeigen
    var k = URLComponents(); k.scheme = "mailto"; k.path = an
    k.queryItems = [URLQueryItem(name: "subject", value: betreff), URLQueryItem(name: "body", value: text)]
    if let u = k.url { NSWorkspace.shared.open(u) }
    if !dateien.isEmpty { NSWorkspace.shared.activateFileViewerSelecting(dateien) }
    return false
}

// MARK: - PDF-Ansicht: jedes PDF öffnet sich zuerst hier

final class PdfFenster: NSObject, NSWindowDelegate {
    static var offen: [PdfFenster] = []
    let fenster: NSWindow
    let ansicht = PDFView()
    let datei: URL
    let info: [String: Any]
    weak var web: WKWebView?

    var vorschau: Bool { (info["vorschau"] as? Bool) ?? false }
    var mail: [String: Any] { (info["mail"] as? [String: Any]) ?? [:] }

    init(datei: URL, info: [String: Any], web: WKWebView?) {
        self.datei = datei; self.info = info; self.web = web
        fenster = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 860, height: 1000),
                           styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        super.init()
        fenster.title = (info["titel"] as? String) ?? datei.lastPathComponent
        fenster.isReleasedWhenClosed = false
        fenster.delegate = self
        fenster.minSize = NSSize(width: 640, height: 520)
        fenster.backgroundColor = NSColor(red: 0.043, green: 0.051, blue: 0.047, alpha: 1)

        ansicht.document = PDFDocument(url: datei)
        ansicht.autoScales = true
        ansicht.displayMode = .singlePageContinuous
        ansicht.backgroundColor = NSColor(red: 0.12, green: 0.13, blue: 0.13, alpha: 1)
        ansicht.translatesAutoresizingMaskIntoConstraints = false

        let leiste = NSStackView(); leiste.orientation = .horizontal; leiste.spacing = 8
        leiste.edgeInsets = NSEdgeInsets(top: 10, left: 14, bottom: 10, right: 14)
        leiste.translatesAutoresizingMaskIntoConstraints = false
        leiste.wantsLayer = true; leiste.layer?.backgroundColor = NSColor(red: 0.043, green: 0.051, blue: 0.047, alpha: 1).cgColor

        let hinweis = NSTextField(labelWithString: vorschau ? "Ansicht – noch nicht gespeichert" : "Gespeichert: " + relativ(datei))
        hinweis.textColor = vorschau ? NSColor(red: 0.722, green: 1.0, blue: 0.173, alpha: 1) : NSColor(white: 0.75, alpha: 1)
        hinweis.font = .systemFont(ofSize: 12, weight: .semibold); hinweis.lineBreakMode = .byTruncatingMiddle
        hinweis.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        leiste.addArrangedSubview(hinweis)
        let feder = NSView(); feder.setContentHuggingPriority(.defaultLow, for: .horizontal); leiste.addArrangedSubview(feder)

        func knopf(_ t: String, _ s: Selector, haupt: Bool = false) {
            let b = NSButton(title: t, target: self, action: s)
            b.bezelStyle = .rounded; b.controlSize = .large
            if haupt { b.keyEquivalent = "\r"; b.bezelColor = NSColor(red: 0.722, green: 1.0, blue: 0.173, alpha: 1) }
            leiste.addArrangedSubview(b)
        }
        if vorschau, info["id"] != nil {
            knopf((info["speichernText"] as? String) ?? "Speichern", #selector(speichern), haupt: true)
            if info["mailNachSpeichern"] as? Bool ?? true { knopf("Speichern und per Mail", #selector(speichernMail)) }
        } else if !vorschau {
            knopf("Per Mail schicken", #selector(perMail), haupt: true)
            knopf("Im Finder", #selector(imFinder))
        }
        knopf("Herunterladen …", #selector(herunterladen))
        knopf("Drucken", #selector(drucken))
        knopf("Schließen", #selector(schliessen))

        let inhalt = NSView(); inhalt.addSubview(leiste); inhalt.addSubview(ansicht)
        NSLayoutConstraint.activate([
            leiste.topAnchor.constraint(equalTo: inhalt.topAnchor), leiste.leadingAnchor.constraint(equalTo: inhalt.leadingAnchor),
            leiste.trailingAnchor.constraint(equalTo: inhalt.trailingAnchor),
            ansicht.topAnchor.constraint(equalTo: leiste.bottomAnchor), ansicht.leadingAnchor.constraint(equalTo: inhalt.leadingAnchor),
            ansicht.trailingAnchor.constraint(equalTo: inhalt.trailingAnchor), ansicht.bottomAnchor.constraint(equalTo: inhalt.bottomAnchor)])
        fenster.contentView = inhalt
        fenster.center()
        fenster.makeKeyAndOrderFront(nil)
        PdfFenster.offen.append(self)
    }

    func js(_ s: String) { web?.evaluateJavaScript(s) }
    var idText: String { ((info["id"] as? String) ?? "").replacingOccurrences(of: "\"", with: "") }

    @objc func speichern() { js("window.pdfAktion && pdfAktion(\"speichern\", \"\(idText)\")"); schliessen() }
    @objc func speichernMail() { js("window.pdfAktion && pdfAktion(\"mail\", \"\(idText)\")"); schliessen() }
    @objc func perMail() {
        _ = mailOeffnen(an: (mail["an"] as? String) ?? "", betreff: (mail["betreff"] as? String) ?? "", text: (mail["text"] as? String) ?? "", dateien: [datei])
        js("window.pdfGemailt && pdfGemailt(\"\(idText)\", \"\(relativ(datei).replacingOccurrences(of: "\"", with: ""))\")")
    }
    @objc func imFinder() { NSWorkspace.shared.activateFileViewerSelecting([datei]) }
    @objc func herunterladen() {
        let p = NSSavePanel()
        p.nameFieldStringValue = (info["dateiname"] as? String) ?? datei.lastPathComponent
        p.allowedContentTypes = [.pdf]
        p.directoryURL = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask).first
        p.beginSheetModal(for: fenster) { r in
            guard r == .OK, let z = p.url else { return }
            try? FileManager.default.removeItem(at: z)
            do { try FileManager.default.copyItem(at: self.datei, to: z); NSWorkspace.shared.activateFileViewerSelecting([z]) }
            catch { NSAlert(error: error).runModal() }
        }
    }
    @objc func drucken() { ansicht.print(with: NSPrintInfo.shared, autoRotate: true) }
    @objc func schliessen() { fenster.close() }
    func windowWillClose(_ n: Notification) { PdfFenster.offen.removeAll { $0 === self } }
}

// MARK: - PDF bauen

/// m: modus ("vorschau"|"fest"), art, rel (Zielordner relativ), datei (Dateiname ohne .pdf), daten (JSON-Text),
///    nieUeberschreiben (Rechnungen), ansicht (Infos für die PDF-Ansicht)
func dokumentBauen(_ m: [String: Any], fertig: @escaping ([String: Any]?, String?) -> Void) {
    let modus = (m["modus"] as? String) ?? "vorschau", art = (m["art"] as? String) ?? ""
    guard ["vorschau", "fest"].contains(modus), ["angebot", "rechnung", "storno", "bericht", "protokoll", "konzept"].contains(art)
    else { fertig(nil, "unbekannte Art"); return }
    guard let py = pythonPfad() else { fertig(nil, "Python fehlt im Programm. Bitte Flurakio KI-Beratung neu herunterladen."); return }
    guard let text = m["daten"] as? String, let roh = text.data(using: .utf8),
          var d = (try? JSONSerialization.jsonObject(with: roh)) as? [String: Any] else { fertig(nil, "keine Daten"); return }
    let name = sauber((m["datei"] as? String) ?? art)
    var pdf: URL, xml: URL
    if modus == "fest" {
        guard let dir = sichererPfad((m["rel"] as? String) ?? "") else { fertig(nil, "Zielordner nicht erlaubt"); return }
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        pdf = dir.appendingPathComponent(name + ".pdf"); xml = dir.appendingPathComponent(name + "_XRechnung.xml")
        if FileManager.default.fileExists(atPath: pdf.path) {
            if (m["nieUeberschreiben"] as? Bool) == true { fertig(nil, "\(pdf.lastPathComponent) gibt es schon. Rechnungen werden nie überschrieben."); return }
            var i = 2
            while FileManager.default.fileExists(atPath: dir.appendingPathComponent("\(name)_\(i).pdf").path) { i += 1 }
            pdf = dir.appendingPathComponent("\(name)_\(i).pdf")
        }
    } else {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("FlurakioKIBeratung")
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let f = DateFormatter(); f.dateFormat = "HHmmss"
        pdf = dir.appendingPathComponent("Ansicht_\(name)_\(f.string(from: Date())).pdf"); xml = dir.appendingPathComponent("leer.xml")
    }
    d["modus"] = modus; d["art"] = art; d["pdf"] = pdf.path; d["xml"] = modus == "fest" ? xml.path : ""
    let skript = Bundle.main.resourceURL!.appendingPathComponent("belege/dokument_bauen.py")
    guard let ein = try? JSONSerialization.data(withJSONObject: d) else { fertig(nil, "Daten nicht lesbar"); return }
    DispatchQueue.global(qos: .userInitiated).async {
        let p = Process(); p.executableURL = URL(fileURLWithPath: py); p.arguments = ["-I", "-B", skript.path]
        p.currentDirectoryURL = skript.deletingLastPathComponent()
        let rein = Pipe(), raus = Pipe(), fehl = Pipe(); p.standardInput = rein; p.standardOutput = raus; p.standardError = fehl
        var antwort: [String: Any]? = nil, fehler: String? = nil
        do {
            try p.run(); rein.fileHandleForWriting.write(ein); try? rein.fileHandleForWriting.close()
            let out = raus.fileHandleForReading.readDataToEndOfFile(); let err = fehl.fileHandleForReading.readDataToEndOfFile(); p.waitUntilExit()
            if var a = (try? JSONSerialization.jsonObject(with: out)) as? [String: Any] {
                if (a["ok"] as? Bool) == true {
                    a["pfad"] = pdf.path
                    a["pdf"] = modus == "fest" ? relativ(pdf) : pdf.path
                    a["xmlDatei"] = (a["xml"] as? Bool) == true ? relativ(xml) : ""
                }
                antwort = a
            } else { fehler = "PDF ging nicht: " + (String(data: err, encoding: .utf8) ?? "").suffix(400) }
        } catch { fehler = "Python startet nicht: \(error.localizedDescription)" }
        DispatchQueue.main.async { fertig(antwort, fehler) }
    }
}

// MARK: - Brücke zur Oberfläche

class Bruecke: NSObject, WKScriptMessageHandlerWithReply {
    var fehlversuche = 0
    var gesperrtBis = Date.distantPast
    weak var web: WKWebView?

    func userContentController(_ uc: WKUserContentController, didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?) -> Void) {
        guard let m = message.body as? [String: Any], let a = m["a"] as? String else { replyHandler(nil, "unbekannt"); return }
        switch a {
        case "pruefen":   // freie Fassung: keine PIN
            replyHandler(["ok": true], nil)
        case "laden":
            let t = (try? String(contentsOf: datenDatei(), encoding: .utf8)) ?? ""
            replyHandler(["daten": t, "ordner": ordner().path], nil)
        case "speichern":
            guard let t = m["daten"] as? String else { replyHandler(nil, "keine Daten"); return }
            do {
                try t.write(to: datenDatei(), atomically: true, encoding: .utf8)
                let s = ordner().appendingPathComponent("_Sicherungen")   // eine Sicherung pro Tag
                try? FileManager.default.createDirectory(at: s, withIntermediateDirectories: true)
                let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd"
                try? t.write(to: s.appendingPathComponent("KI_Beratung_Daten_\(f.string(from: Date())).json"), atomically: true, encoding: .utf8)
                replyHandler(["ok": true], nil)
            } catch { replyHandler(nil, "Speichern ging nicht: \(error.localizedDescription)") }
        case "dokument":
            dokumentBauen(m) { a, f in
                if let a = a, (a["ok"] as? Bool) == true, (m["zeigen"] as? Bool) ?? true, let pfad = a["pfad"] as? String {
                    var info = (m["ansicht"] as? [String: Any]) ?? [:]
                    info["vorschau"] = (m["modus"] as? String) != "fest"
                    _ = PdfFenster(datei: URL(fileURLWithPath: pfad), info: info, web: self.web)
                }
                replyHandler(a, f)
            }
        case "ansehen":
            // vorhandenes PDF aus dem Programmordner in der Ansicht öffnen
            guard let rel = m["datei"] as? String, let u = sichererPfad(rel), FileManager.default.fileExists(atPath: u.path)
            else { replyHandler(nil, "Datei nicht gefunden"); return }
            var info = (m["ansicht"] as? [String: Any]) ?? [:]; info["vorschau"] = false
            _ = PdfFenster(datei: u, info: info, web: web)
            replyHandler(["ok": true], nil)
        case "finder":
            guard let rel = m["datei"] as? String, let u = sichererPfad(rel) else { replyHandler(nil, "Datei nicht gefunden"); return }
            if FileManager.default.fileExists(atPath: u.path) { NSWorkspace.shared.activateFileViewerSelecting([u]) }
            else { try? FileManager.default.createDirectory(at: u, withIntermediateDirectories: true); NSWorkspace.shared.open(u) }
            replyHandler(["ok": true], nil)
        case "gibtEs":
            let liste = (m["dateien"] as? [String]) ?? []
            replyHandler(["da": liste.map { r in sichererPfad(r).map { FileManager.default.fileExists(atPath: $0.path) } ?? false }], nil)
        case "mail":
            let dateien = ((m["dateien"] as? [String]) ?? []).compactMap { sichererPfad($0) }.filter { FileManager.default.fileExists(atPath: $0.path) }
            let ok = mailOeffnen(an: (m["an"] as? String) ?? "", betreff: (m["betreff"] as? String) ?? "", text: (m["text"] as? String) ?? "", dateien: dateien)
            replyHandler(["ok": true, "ersatz": !ok, "anhaenge": dateien.map { $0.lastPathComponent }], nil)
        case "firmaVorschlag":
            replyHandler(["firma": [:]], nil)   // freie Fassung: kein CRM
        case "kopieren":
            NSPasteboard.general.clearContents(); NSPasteboard.general.setString((m["text"] as? String) ?? "", forType: .string)
            replyHandler(["ok": true], nil)
        case "link":
            if let s = m["url"] as? String, let u = URL(string: s), ["tel", "mailto"].contains(u.scheme ?? "") {
                NSWorkspace.shared.open(u); replyHandler(["ok": true], nil)
            } else { replyHandler(nil, "Link nicht erlaubt") }
        default:
            replyHandler(nil, "unbekannt")
        }
    }
}

class Steuerung: NSObject, NSApplicationDelegate, WKNavigationDelegate, NSWindowDelegate {
    var fenster: NSWindow!
    var web: WKWebView!
    let bruecke = Bruecke()

    func applicationDidFinishLaunching(_ n: Notification) {
        fensterStart()
    }

    func fensterStart() {
        let conf = WKWebViewConfiguration()
        conf.userContentController.addScriptMessageHandler(bruecke, contentWorld: .page, name: "fl")
        web = WKWebView(frame: .zero, configuration: conf)
        bruecke.web = web
        web.navigationDelegate = self
        web.setValue(false, forKey: "drawsBackground")
        fenster = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1400, height: 900),
                           styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                           backing: .buffered, defer: false)
        fenster.title = TITEL
        fenster.titlebarAppearsTransparent = true
        fenster.titleVisibility = .hidden
        fenster.backgroundColor = NSColor(red: 0.043, green: 0.051, blue: 0.047, alpha: 1)
        fenster.minSize = NSSize(width: 1080, height: 700)
        fenster.contentView = web
        fenster.delegate = self
        fenster.center()
        fenster.setFrameAutosaveName("FlurakioKIBeratungFenster")
        fenster.makeKeyAndOrderFront(nil)
        let index = Bundle.main.resourceURL!.appendingPathComponent("web/index.html")
        web.loadFileURL(index, allowingReadAccessTo: index.deletingLastPathComponent())
        let nc = NSWorkspace.shared.notificationCenter
        for name in [NSWorkspace.screensDidSleepNotification, NSWorkspace.sessionDidResignActiveNotification, NSWorkspace.willSleepNotification] {
            nc.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in self?.web.evaluateJavaScript("window.speichernJetzt && speichernJetzt()") }
        }
        baueMenue()
        NSApp.activate(ignoringOtherApps: true)
    }

    func baueMenue() {
        let haupt = NSMenu()
        let appItem = NSMenuItem(); haupt.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Über \(TITEL)", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "\(TITEL) ausblenden", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "\(TITEL) beenden", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu
        let editItem = NSMenuItem(); haupt.addItem(editItem)
        let edit = NSMenu(title: "Bearbeiten")
        edit.addItem(withTitle: "Widerrufen", action: Selector(("undo:")), keyEquivalent: "z")
        edit.addItem(withTitle: "Wiederholen", action: Selector(("redo:")), keyEquivalent: "Z")
        edit.addItem(.separator())
        edit.addItem(withTitle: "Ausschneiden", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        edit.addItem(withTitle: "Kopieren", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        edit.addItem(withTitle: "Einsetzen", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        edit.addItem(withTitle: "Alles auswählen", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = edit
        let fItem = NSMenuItem(); haupt.addItem(fItem)
        let fm = NSMenu(title: "Fenster")
        fm.addItem(withTitle: "Schließen", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        fm.addItem(withTitle: "Im Dock ablegen", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        fItem.submenu = fm
        NSApp.mainMenu = haupt
        NSApp.windowsMenu = fm
    }

    @objc func sperren() { web.evaluateJavaScript("window.sperren && sperren()") }

    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if let u = a.request.url, u.scheme != "file", u.scheme != "about" { NSWorkspace.shared.open(u); decisionHandler(.cancel); return }
        decisionHandler(.allow)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { false }
    func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows: Bool) -> Bool {
        if !hasVisibleWindows { fenster?.makeKeyAndOrderFront(nil) }
        return true
    }
    func windowWillClose(_ n: Notification) {
        // Hauptfenster zu: Programm beenden (PDF-Fenster allein halten es nicht offen)
        if (n.object as? NSWindow) === fenster { NSApp.terminate(nil) }
    }
}

let app = NSApplication.shared
let steuerung = Steuerung()
app.delegate = steuerung
app.setActivationPolicy(.regular)
app.run()
