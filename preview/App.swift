import SwiftUI

@main
struct GhostgramPluginPreview: App {
    @StateObject private var model: GGPluginModel
    private let screen: String

    init() {
        let args = CommandLine.arguments
        let screen = args.firstIndex(of: "--screen").flatMap { index in
            index + 1 < args.count ? args[index + 1] : nil
        } ?? "manager"
        self.screen = screen
        var prefs = GGPluginPreferences()
        prefs.pinned = ["gg_calc", "gg_cleanLinks"]
        prefs.color = "blue"
        let samples = Bundle.main.bundleURL.appendingPathComponent("plugins", isDirectory: true)
        for name in ["caps.plugin", "typography.plugin", "neat.ggplugin", "meeting.ggplugin"] {
            if let item = try? GGPluginImport.read(samples.appendingPathComponent(name), name: name) {
                try? prefs.install(item)
            }
        }
        try? GGPluginRegistry.shared.save(prefs, for: 160019)
        let input: GGPluginInput?
        if screen == "actions" {
            input = GGPluginInput(text: "Посмотри статью\nhttps://example.org/read?id=42&utm_source=tg\nОбсудим вечером?", author: "Алексей",
                                  messageID: 456, timestamp: 1764345300)
        } else if screen == "result" {
            input = GGPluginInput(text: "(125 + 75) × 3", author: "Алексей", messageID: 458, timestamp: 1764345300)
        } else { input = nil }
        let options = [
            GGPluginAppearanceOption(title: "Секунды во времени сообщений", current: true, change: { _ in }),
            GGPluginAppearanceOption(title: "Широкие посты в каналах", current: false, change: { _ in }),
            GGPluginAppearanceOption(title: "Скрывать число просмотров", current: false, change: { _ in }),
            GGPluginAppearanceOption(title: "Пузырьки без хвостиков", current: true, change: { _ in }),
            GGPluginAppearanceOption(title: "Индикатор онлайн у аватарок", current: true, change: { _ in })
        ]
        let model = GGPluginModel(key: 160019, input: input, options: options, allowed: { true })
        if screen == "result", let calc = prefs.active.first(where: { $0.command == ".calc" }) { model.apply(calc) }
        _model = StateObject(wrappedValue: model)
    }

    var body: some Scene {
        WindowGroup {
            ZStack {
                Color(.systemGroupedBackground).ignoresSafeArea()
                Text("Ghostgram").font(.title2.weight(.semibold)).foregroundStyle(.secondary)
            }.preferredColorScheme(.dark)
            .sheet(isPresented: .constant(true)) {
                Group {
                    if screen == "appearance" {
                        NavigationView { GGPluginAppearance(model: model) }.navigationViewStyle(.stack)
                    } else if screen == "editor" {
                        GGPluginEditor(model: model, editing: nil)
                    } else {
                        GGPluginRoot(model: model)
                    }
                }
                .tint(model.accent)
                .preferredColorScheme(.dark)
                .presentationDetents([.large])
                .presentationDragIndicator(.visible)
            }
        }
    }
}
