"""Compile the plugin UI with Apple's SDK, then run the native core tests on the Mac."""
from pathlib import Path
import subprocess
import tempfile

base = Path.cwd() / "Ghostgram/Features/Messages/Sources"
sources = base / "Plugins"
repo = Path(__file__).resolve().parent
all_files = sorted(sources.glob("*.swift"))
swiftui = [str(path) for path in all_files if path.name != "GGPluginHooks.swift"]
assert len(swiftui) == 7 and len(all_files) == 8
assert (base / "GGMessagesModule.swift").read_text().count("GGPluginHooks.register()") == 1
assert "//Ghostgram/Features/Appearance:GGAppearanceSettings" in (base.parent / "BUILD").read_text()
subprocess.run(["xcrun", "swiftc", "-frontend", "-parse", *map(str, all_files)], check=True)
sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"], text=True).strip()
subprocess.run(["xcrun", "--sdk", "iphoneos", "swiftc", "-sdk", sdk, "-target", "arm64-apple-ios15.0",
    "-swift-version", "5", "-warnings-as-errors", "-parse-as-library", "-module-name", "PluginCheck",
    "-typecheck", *swiftui], check=True)
core = [str(sources / ("GGPlugin" + name + ".swift")) for name in ["Core", "Math", "Import", "Registry"]]
with tempfile.TemporaryDirectory() as temporary:
    tests = str(Path(temporary) / "tests")
    subprocess.run(["xcrun", "--sdk", "macosx", "swiftc", "-swift-version", "5", "-parse-as-library",
                    *core, str(repo / "tests/PluginTests.swift"), "-o", tests], check=True)
    subprocess.run([tests, str(repo / "plugins")], check=True)
print("Plugin UI checked with the iOS SDK. Plugin core and sample files passed native tests.")
