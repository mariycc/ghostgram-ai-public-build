"""Check the video feature with Apple's SDK before the full Telegram build."""
from pathlib import Path
import platform
import subprocess
import tempfile

assert platform.system() == "Darwin", "Run this preflight on the Xcode runner"
sources = Path.cwd() / "Ghostgram/Features/Video/Sources"
sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"], text=True).strip()
flags = ["xcrun", "--sdk", "iphoneos", "swiftc", "-sdk", sdk,
         "-target", "arm64-apple-ios15.0", "-swift-version", "5"]

# Only Telegram interfaces are substituted. Apple frameworks, including the picker,
# SwiftUI screen and every AVKit delegate method, come from the real iPhone SDK.
interfaces = {
    "SwiftSignalKit": """
public protocol Disposable { func dispose() }
public enum NoError {}
private struct EmptyDisposable: Disposable { func dispose() {} }
public struct Signal<T, E> {
    public static func complete() -> Self { Self() }
    public func start(next: @escaping (T) -> Void) -> Disposable { EmptyDisposable() }
}
infix operator |> : AdditionPrecedence
public func |> <A, B>(left: A, right: (A) -> B) -> B { right(left) }
public func deliverOnMainQueue<T, E>(_ signal: Signal<T, E>) -> Signal<T, E> { signal }
""",
    "TelegramAudio": """
import SwiftSignalKit
public enum ManagedAudioSessionType { case play(mixWithOthers: Bool) }
public protocol ManagedAudioSession {
    func push(audioSessionType: ManagedAudioSessionType, activate: @escaping (Bool) -> Void,
              deactivate: @escaping (Bool) -> Signal<Void, NoError>) -> Disposable
}
""",
    "GGCore": """
public struct GGAccountID { public let rawValue: Int64 }
public struct AccountRecordID { public var gg: GGAccountID { fatalError() } }
public struct AccountHook {
    public func register(_ body: @escaping (AccountRecordID) -> Void) {}
}
public enum GGAccountHooks { public static let accountWillBeRemoved = AccountHook() }
""",
    "TelegramCore": "public enum TelegramCoreInterface {}\n",
    "AccountContext": """
import GGCore
import SwiftSignalKit
import TelegramAudio
public struct Account { public let id: AccountRecordID }
public struct ActiveAccounts { public let primary: AccountContext? }
public struct MediaManager { public var audioSession: ManagedAudioSession { fatalError() } }
public class SharedAccountContext {
    public var mediaManager: MediaManager { fatalError() }
    public var activeAccountContexts: Signal<ActiveAccounts, NoError> { fatalError() }
}
public class AccountContext {
    public var sharedContext: SharedAccountContext { fatalError() }
    public var account: Account { fatalError() }
}
""",
    "GGSettingsUI": """
import UIKit
import AccountContext
import GGCore
public struct GGMenuContext {
    public var context: AccountContext { fatalError() }
    public var accountID: GGAccountID { fatalError() }
    public var navigationController: UIViewController? { nil }
    public func presentNative(_ controller: UIViewController) {}
}
public struct GGMenuSectionID { public init(_ value: String) {} }
public enum GGMenuCategory { case media }
public enum GGMenuScreen { case category(GGMenuCategory) }
public struct GGMenuSectionDescriptor {
    public init(id: GGMenuSectionID, screen: GGMenuScreen, order: Int, header: @escaping () -> String) {}
}
public enum GGMenuIcon { case system(String) }
public enum GGMenuKind { case action((GGMenuContext) -> Void) }
public struct GGMenuRow {
    public init(id: String, section: GGMenuSectionID, order: Int, title: @escaping () -> String,
                subtitle: @escaping () -> String, icon: GGMenuIcon, kind: GGMenuKind,
                searchKeywords: @escaping () -> [String]) {}
}
public enum GGMenuRegistry {
    public static func register(section: GGMenuSectionDescriptor) {}
    public static func register(_ row: GGMenuRow) {}
}
""",
}
with tempfile.TemporaryDirectory(prefix="ggvideo-interfaces-") as temporary:
    stage = Path(temporary)
    for name, source in interfaces.items():
        path = stage / (name + ".swift")
        path.write_text(source, encoding="utf-8")
        subprocess.run(flags + ["-I", temporary, "-parse-as-library", "-emit-module",
            "-module-name", name, str(path), "-emit-module-path", str(stage / (name + ".swiftmodule"))], check=True)
    inputs = sorted(str(p) for p in sources.glob("*.swift"))
    assert len(inputs) == 6, inputs
    subprocess.run(flags + ["-I", temporary, "-warnings-as-errors", "-typecheck",
        "-module-name", "GGVideoAppleAPICheck"] + inputs, check=True)
print("Video feature type-checked with the real iOS SDK. Full Telegram integration is built afterwards.")
