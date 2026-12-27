from pathlib import Path
import plistlib
import sys

GROUP = "group.b04566a70ac7ecfb.5"
ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
paths = [
    "Ghostgram/GGCore/Sources/Settings/GGMigrations.swift",
    "Telegram/BroadcastUpload/BroadcastUploadExtension.swift",
    "Telegram/NotificationContent/NotificationViewController.swift",
    "Telegram/NotificationService/Sources/NotificationService.swift",
    "Telegram/Share/ShareRootController.swift",
    "Telegram/SiriIntents/IntentHandler.swift",
    "Telegram/WidgetKitWidget/TodayViewController.swift",
    "submodules/DebugSettingsUI/Sources/DebugController.swift",
    "submodules/TelegramUI/Sources/AppDelegate.swift",
    "submodules/WidgetItems/Sources/WidgetItems.swift",
]
patterns = [
    r'"group.\(baseAppBundleId)"',
    r'"group.\(bundleIdentifier)"',
    r'"group.\(Bundle.main.bundleIdentifier!)"',
    r'"group.\(Bundle.main.bundleIdentifier ?? "")"',
]
changes = {}
for name in paths:
    path = ROOT / name
    old = path.read_text(encoding="utf-8")
    new = old
    count = 0
    for pattern in patterns:
        count += new.count(pattern)
        new = new.replace(pattern, '"' + GROUP + '"')
    assert count > 0, f"No group expression in {name}"
    if name.endswith("/AppDelegate.swift"):
        # Keep the PasscodeCore checks intact and use a private keychain group
        # whose suffix matches the configured shared group.
        marker = "BuildConfig.keychainAccessGroup(baseAppBundleId: baseAppBundleId)"
        assert new.count(marker) == 1
        new = new.replace(marker, 'BuildConfig.keychainAccessGroup(baseAppBundleId: "' + GROUP[6:] + '")')
    if name in {
        "submodules/WidgetItems/Sources/WidgetItems.swift",
        "Telegram/BroadcastUpload/BroadcastUploadExtension.swift",
        "submodules/TelegramUI/Sources/AppDelegate.swift",
    }:
        # These three first bindings served only the derived App Group.
        # Keep evaluation of the expression and its validation dependencies.
        # Siri and WidgetKit still use baseAppBundleId after the App Group is resolved.
        assert "let baseAppBundleId =" in new
        new = new.replace("let baseAppBundleId =", "let _ =", 1)
    if name in {"Telegram/SiriIntents/IntentHandler.swift", "Telegram/WidgetKitWidget/TodayViewController.swift"}:
        assert "let baseAppBundleId =" in new, f"Required bundle identifier declaration missing in {name}"
    if name.endswith("/GGMigrations.swift"):
        marker = "if groupIdentifier == nil, let bundleIdentifier = Bundle.main.bundleIdentifier {"
        assert new.count(marker) == 1
        new = new.replace(marker, "if groupIdentifier == nil, Bundle.main.bundleIdentifier != nil {", 1)
    changes[path] = new

build = ROOT / "Telegram/BUILD"
old = build.read_text(encoding="utf-8")
assert old.count("group.{telegram_bundle_id}") == 2
changes[build] = old.replace("group.{telegram_bundle_id}", GROUP)
for path, new in changes.items():
    path.write_text(new, encoding="utf-8")

# This file contains only the capability needed for signing, never a private key.
entitlements = {"com.apple.security.application-groups": [GROUP],
                "com.apple.developer.usernotifications.communication": True}
(ROOT.parent / "Ghostgram-AppGroups.plist").write_bytes(plistlib.dumps(entitlements))
(ROOT.parent / "INSTALL-RU.txt").write_text("""Ghostgram AI — установка через LCSign

Подписывайте IPA с настройками прав по умолчанию в новом проекте LCSign.
Старый Ghostgram-AppGroups.plist импортировать не нужно. LCSign должен использовать права своего профиля.
Сохраните прежний Bundle ID для обновления установленного приложения. Удалять приложение не требуется.

Фоновые уведомления:
Настройки Ghostgram → Сообщения → «Уведомления (Sideload)» (также доступно в «Ещё»).
Включите «Фоновый Keep-Alive», выключите «Скрывать текст сообщений» и разрешите уведомления в iOS.
Настройки показа превью Telegram и блокировка приложения продолжают действовать.
Фото отправителя по умолчанию показывается миниатюрой; расположение определяет iOS.
Если фото ещё нет в кеше, используются инициалы.

Keep-Alive требует оставить приложение в многозадачности, может увеличивать расход батареи
и зависит от фоновых ограничений iOS. После смахивания карточки он не работает.
Для уведомлений после полного закрытия есть Web Push релей (Bark / ntfy / webhook).
Он выключен по умолчанию и требует отдельно настроенного своего сервера и получателя.
Никакой релей автоматически не развёрнут; ключи и переписка никуда не отправляются без настройки.
""", encoding="utf-8")
print(f"Configured {GROUP} in {len(changes)} source/build files.")
