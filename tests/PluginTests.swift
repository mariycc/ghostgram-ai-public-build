import Foundation

@main struct PluginTests {
    static func main() {
        do { try run() }
        catch {
            FileHandle.standardError.write(Data(("FAILED \(error)\n").utf8))
            exit(1)
        }
    }
    struct Failure: Error { let name: String }
    static func run() throws {
        var count = 0
        func test(_ value: Bool, _ name: String) throws {
            guard value else { throw Failure(name: name) }
            count += 1
        }
        func reject(_ name: String, _ body: () throws -> Void) throws {
            do { try body() } catch { count += 1; return }
            throw Failure(name: name)
        }
        let path = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        var state = GGPluginPreferences()
        try test(state.active.count == 10, "built-in count")
        try test(state.intercept("обычный текст") == .ignore, "plain")
        try test(state.intercept(".calc2 1+1") == .ignore, "exact token")
        try test(state.intercept(".plugins") == .manager, "manager")
        try test(state.intercept(".plugins abc") == .ignore, "manager with args")
        try test(state.intercept(".calc (125 + 75) × 3") == .draft("600"), "arithmetic")
        try test(state.intercept(".calc 200*15%") == .draft("30"), "percent")
        try test(state.intercept(".CALC -(3,5 + 0,5) ÷ 2") == .draft("-2"), "comma")
        try reject("division by zero") { _ = try GGPluginMath.calculate("1/0") }
        try reject("syntax") { _ = try GGPluginMath.calculate("15 17") }
        try reject("excess nesting") { _ = try GGPluginMath.calculate(String(repeating: "(", count: 100) + "2") }
        try test(state.intercept(".unit 2,5 км в м") == .draft("2500 м"), "length")
        try test(state.intercept(".unit 32 f c") == .draft("0 °C"), "temperature")
        try test(state.intercept(".unit 2 GiB MiB") == .draft("2048 MiB"), "binary")
        try reject("incompatible units") { _ = try GGPluginMath.convert("10 л кг") }
        try reject("invalid hour") { _ = try GGPluginMath.time("30:60 UTC Москва") }
        try test(try GGPluginMath.time("23:15 UTC Москва", today: Date(timeIntervalSince1970: 1735732800)) == "02:15 · 02.01 · Москва", "time next day")
        try test(state.intercept(".fix Ghbdtn!") == .draft("Привет!"), "layout")
        try test(state.intercept(".fix Руддщ") == .draft("Hello"), "reverse layout")
        try test(state.intercept(".tidy раз \t два\nтри") == .draft("раз два три"), "tidy")
        try test(state.intercept(".zalgo A\u{0301}\u{0302}\u{0303}🏳️") == .draft("A\u{0301}🏳️"), "combining")
        let msg = GGPluginInput(text: "Я здесь\nПривет!", author: "Аня", messageID: 12, timestamp: 1, edited: 3, replyID: 88, forwarded: true)
        try test(msg.details.contains("12") && msg.details.contains("88") && msg.details.contains("Слов · 3"), "metadata")
        try test(try state.all.first { $0.command == ".quote" }?.run(msg) == "› Я здесь\n› Привет!\n— Аня", "quote")
        try test(state.intercept(".clean 📷 (https://example.org/r?q=a%2Bb&utm_source=foo#bio), https://abc.de/?fbclid=123.") == .draft("📷 (https://example.org/r?q=a%2Bb#bio), https://abc.de/."), "clean URLs")
        try test(state.intercept(".links https://example.com/ab(x) https://example.com/ab(x) https://t.me/abc") == .draft("https://example.com/ab(x)\nhttps://t.me/abc"), "balanced de-dup")
        let signed = "https://example.org/a?sig=aa&utm_campaign=promo"
        try test(state.intercept(".clean " + signed) == .draft(signed), "signed links")
        try reject("no URLs") { _ = try GGPluginText.urls("none", onlyLinks: false) }
        for name in ["caps.plugin", "typography.plugin", "neat.ggplugin", "meeting.ggplugin"] {
            let item = try GGPluginImport.read(path.appendingPathComponent(name), name: name)
            try state.install(item)
            try test(try GGPluginImport.decode(GGPluginImport.export(item), name: "roundtrip.ggplugin") == item, name)
            try reject("duplicate") { try state.install(item) }
        }
        try test(state.intercept(".caps Привет, iPhone") == .draft("ПРИВЕТ, IPHONE"), "caps")
        try test(state.intercept(".typo ... -> тест -- да") == .draft("… → тест — да"), "typography")
        try test(state.intercept(".neat   раз    два...") == .draft("«раз два…»"), "neat")
        try test(state.intercept(".meet в 19:00") == .draft("Встретимся в 19:00? Если неудобно, предложи своё время."), "meeting")
        if CommandLine.arguments.count > 2 {
            let fixture = URL(fileURLWithPath: CommandLine.arguments[2])
            try state.install(GGPluginImport.read(fixture, name: "hello.plugin"))
            try test(state.intercept(".hello Анна") == .draft("Hello, Анна!"), "SDK greeting")
        }
        let caps = try Data(contentsOf: path.appendingPathComponent("caps.plugin"))
        try reject("unsupported code") { _ = try GGPluginImport.decode(caps + Data("\nimport requests\n".utf8), name: "more.plugin") }
        try reject("unknown file") { _ = try GGPluginImport.decode(caps, name: "archive.elyx") }
        try reject("oversize") { _ = try GGPluginImport.decode(Data(count: 49153), name: "new.plugin") }
        try reject("unknown key") {
            let data = Data(#"{"id":"aa","name":"aa","command":".bb","format":1,"steps":[{"kind":"trim","url":"aa"}]}"#.utf8)
            _ = try GGPluginImport.decode(data, name: "x.json")
        }
        var custom = GGTextPlugin(format: 1, id: "test_me", name: "Ответ", command: ".hey", steps: [.init(kind: .template, text: "Буду через час!")])
        try state.install(custom)
        try test(state.intercept(".hey") == .draft("Буду через час!"), "no arg reply")
        custom.command = ".hi"
        try state.install(custom, replacing: custom.id)
        try test(state.intercept(".hey") == .ignore, "edit")
        custom.command = ".calc"
        try reject("command collision") { try state.install(custom, replacing: custom.id) }
        custom.command = ".plugins"
        try reject("reserved") { try custom.validate() }
        custom.command = ".other"
        custom.steps = [.init(kind: .details)]
        try reject("metadata") { try custom.validate() }
        custom.steps = [.init(kind: .template, text: "{text}{text}")]
        try reject("expansion") { _ = try custom.run(.init(text: String(repeating: "x", count: 3000))) }
        state.togglePin("caps_ru")
        state.togglePin("typo_ru")
        state.togglePin("test_me")
        try test(state.pinned == ["caps_ru", "typo_ru"], "two pins")
        state.disabled.insert("caps_ru")
        try test(!state.active.contains { $0.id == "caps_ru" }, "hidden disabled")
        if case .problem = state.intercept(".caps test") { count += 1 } else { throw Failure(name: "disabled command") }
        state.uninstall("caps_ru")
        try test(!state.disabled.contains("caps_ru") && state.pinned == ["typo_ru"] && state.intercept(".caps test") == .ignore, "uninstall")
        state.enabled = false
        try test(state.intercept(".time xxx") == .ignore && state.intercept(".plugins") == .manager && state.active.isEmpty, "engine off")
        state.enabled = true
        state.commands = false
        state.menuOnTop = true
        state.compact = true
        state.color = "mint"
        let suite = "test.plugin." + UUID().uuidString
        guard let store = UserDefaults(suiteName: suite) else { throw Failure(name: "ephemeral store") }
        defer { store.removePersistentDomain(forName: suite) }
        let registry = GGPluginRegistry(defaults: store)
        try registry.save(state, for: 1)
        try test(GGPluginRegistry(defaults: store).state(1) == state, "prefs roundtrip")
        try test(registry.state(2) == GGPluginPreferences(), "accounts")
        registry.erase(1)
        try reject("late save") { try registry.save(state, for: 1) }
        try test(GGPluginRegistry(defaults: store).state(1) == GGPluginPreferences(), "removed")
        print("PASS \(count) checks")
    }
}
