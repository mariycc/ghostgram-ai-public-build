import SwiftUI
import UIKit

@MainActor
final class GGPreviewCoordinator: ObservableObject {
    @Published var model: GGPluginModel
    @Published var screen: String
    private let automatic: Bool
    private var running = false

    init() {
        let args = CommandLine.arguments
        let requested = args.firstIndex(of: "--screen").flatMap { index in
            index + 1 < args.count ? args[index + 1] : nil
        } ?? "manager"
        let screen = requested == "all" ? "manager" : requested
        self.automatic = requested == "all"
        self.screen = screen
        self.model = Self.makeModel(screen)
    }

    private static func makeModel(_ screen: String) -> GGPluginModel {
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
        return model
    }

    func captureAll() async {
        guard automatic, !running else { return }
        running = true
        let directory = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        do {
            for name in ["manager", "actions", "appearance", "editor", "result"] {
                screen = name
                model = Self.makeModel(name)
                try await Task.sleep(nanoseconds: 8_000_000_000)
                guard let window = UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene })
                    .flatMap({ $0.windows }).first(where: { $0.isKeyWindow }) else {
                    throw NSError(domain: "GGPreview", code: 1, userInfo: [NSLocalizedDescriptionKey: "No active preview window"])
                }
                var drawn = false
                let picture = UIGraphicsImageRenderer(bounds: window.bounds).image { _ in
                    drawn = window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
                }
                guard drawn, let png = picture.pngData() else {
                    throw NSError(domain: "GGPreview", code: 2, userInfo: [NSLocalizedDescriptionKey: "Preview window did not render"])
                }
                try png.write(to: directory.appendingPathComponent(name + ".png"), options: .atomic)
            }
            try Data("complete".utf8).write(to: directory.appendingPathComponent("complete.txt"), options: .atomic)
        } catch {
            try? Data(error.localizedDescription.utf8).write(to: directory.appendingPathComponent("error.txt"), options: .atomic)
        }
    }
}

@main
struct GhostgramPluginPreview: App {
    @StateObject private var coordinator = GGPreviewCoordinator()

    var body: some Scene {
        WindowGroup {
            ZStack {
                Color(.systemGroupedBackground).ignoresSafeArea()
                Text("Ghostgram").font(.title2.weight(.semibold)).foregroundStyle(.secondary)
            }.preferredColorScheme(.dark)
            .sheet(isPresented: .constant(true)) {
                Group {
                    if coordinator.screen == "appearance" {
                        NavigationView { GGPluginAppearance(model: coordinator.model) }.navigationViewStyle(.stack)
                    } else if coordinator.screen == "editor" {
                        GGPluginEditor(model: coordinator.model, editing: nil)
                    } else {
                        GGPluginRoot(model: coordinator.model)
                    }
                }
                .id(coordinator.screen)
                .tint(coordinator.model.accent)
                .preferredColorScheme(.dark)
                .presentationDetents([.large])
                .presentationDragIndicator(.visible)
            }
            .task { await coordinator.captureAll() }
        }
    }
}
