"""Type-check new Apple API calls before building Telegram's full dependency graph."""
from pathlib import Path
import platform
import subprocess
import tempfile

root = Path.cwd()
sources = root / "Ghostgram/Features/Music/Sources"
assert platform.system() == "Darwin", "Run this preflight on the Xcode runner"
sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"], text=True).strip()
flags = ["xcrun", "--sdk", "iphoneos", "swiftc", "-sdk", sdk, "-target", "arm64-apple-ios15.0", "-swift-version", "5"]
with tempfile.TemporaryDirectory(prefix="ggmusic-interfaces-") as tmp:
    stage = Path(tmp)
    # These interfaces replace only Telegram types. UIKit, SwiftUI, AVFoundation and
    # SafariServices are the real iOS SDK. Full Telegram integration is built afterwards.
    signal = stage / "SwiftSignalKit.swift"
    signal.write_text("""
public protocol Disposable { func dispose() }
public enum NoError {}
public struct Signal<T, E> {
    public static func complete() -> Self { Self() }
}
""")
    audio = stage / "TelegramAudio.swift"
    audio.write_text("""
import SwiftSignalKit
public enum ManagedAudioSessionType { case play(mixWithOthers: Bool) }
public protocol ManagedAudioSession {
    func push(audioSessionType: ManagedAudioSessionType, activate: @escaping (Bool) -> Void,
              deactivate: @escaping (Bool) -> Signal<Void, NoError>) -> Disposable
}
""")
    for name, path in [("SwiftSignalKit", signal), ("TelegramAudio", audio)]:
        subprocess.run(flags + ["-I", tmp, "-parse-as-library", "-emit-module", "-module-name", name,
                                str(path), "-emit-module-path", str(stage / (name + ".swiftmodule"))], check=True)
    inputs = sorted(str(p) for p in sources.glob("*.swift") if p.name != "GGMusicModule.swift")
    assert len(inputs) == 6, inputs
    subprocess.run(flags + ["-I", tmp, "-typecheck", "-module-name", "GGMusicAppleAPICheck"] + inputs, check=True)
print("Music screens and player type-checked with the real iOS SDK. Telegram integration will be compiled by Bazel.")
