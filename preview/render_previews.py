"""Capture the actual new SwiftUI views in an iPhone simulator with synthetic data."""
from pathlib import Path
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
import time

root = Path.cwd()
sources = root / "Ghostgram/Features/Messages/Sources/Plugins"
stage = root / "preview-output"
stage.mkdir(exist_ok=True)
app = stage / "GhostgramPreview.app"
app.mkdir(exist_ok=True)

def run(*args, **kw):
    print("Running", " ".join(args), flush=True)
    timeout = kw.pop("timeout", 75)
    return subprocess.run(args, check=True, timeout=timeout, **kw)

def capture(*args):
    print("Reading", " ".join(args), flush=True)
    return subprocess.check_output(args, text=True, timeout=60)

sdk = capture("xcrun", "--sdk", "iphonesimulator", "--show-sdk-path").strip()
architecture = capture("uname", "-m").strip()
assert architecture in ["arm64", "x86_64"], architecture
source_files = sorted(sources.glob("*.swift"))
assert len(source_files) == 8
manifest = {"sources": {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in source_files},
    "base_commit": os.environ["GITHUB_SHA"],
    "description":"Actual Ghostgram SwiftUI plugin views in the iPhone simulator. Synthetic example messages and settings."}
merged = stage / "RootAndPreview.swift"
merged.write_text((sources/"GGPluginRoot.swift").read_text("utf-8") + "\n" + (root/"preview/App.swift").read_text("utf-8"), encoding="utf-8")
compile_files = [str(f) for f in source_files if f.name not in ["GGPluginHooks.swift","GGPluginRoot.swift"]]
run("xcrun", "--sdk", "iphonesimulator", "swiftc", "-sdk", sdk,
    "-target", architecture + "-apple-ios17.0-simulator", "-swift-version", "5",
    "-parse-as-library", "-module-name", "GhostgramPreview",
    *compile_files, str(merged), "-o", str(app / "GhostgramPreview"))
identifier = "org.ghostgram.plugins.preview"
info = {
    "CFBundleIdentifier":identifier, "CFBundleExecutable":"GhostgramPreview",
    "CFBundleName":"GhostgramPreview", "CFBundleDisplayName":"Ghostgram",
    "CFBundlePackageType":"APPL", "CFBundleVersion":"1", "CFBundleShortVersionString":"1.0",
    "MinimumOSVersion":"17.0", "UIDeviceFamily":[1], "UILaunchScreen":{},
    "UISupportedInterfaceOrientations":["UIInterfaceOrientationPortrait"],
    "UIApplicationSceneManifest":{"UIApplicationSupportsMultipleScenes":False},
}
(app/"Info.plist").write_bytes(plistlib.dumps(info))
shutil.copytree(root/"plugins",app/"plugins",dirs_exist_ok=True)
run("codesign","--force","--sign","-",str(app))
types=json.loads(capture("xcrun","simctl","list","devicetypes","--json"))["devicetypes"]
dtype=next(t["identifier"] for t in types if t["name"]=="iPhone 16")
runtimes=json.loads(capture("xcrun","simctl","list","runtimes","--json"))["runtimes"]
available=[r for r in runtimes if r.get("isAvailable") and re.fullmatch(r"com\.apple\.CoreSimulator\.SimRuntime\.iOS-\d+-\d+(?:-\d+)?",r["identifier"])]
assert available, "No generic iOS simulator runtime installed"
print("Generic iOS runtimes", [r["identifier"] for r in available], flush=True)
for entry in sorted(available,key=lambda r:tuple(map(int,re.findall(r"\d+",r.get("version","0")))),reverse=True):
    runtime=entry["identifier"]
    try:
        udid=capture("xcrun","simctl","create","Ghostgram Preview iPhone",dtype,runtime).strip()
        break
    except subprocess.CalledProcessError:
        print("Runtime does not support iPhone 16, checking another installed runtime",flush=True)
else: raise RuntimeError("No installed iOS runtime supports iPhone 16")
device={"name":"iPhone 16"}
manifest.update(device=device["name"],runtime=runtime,udid=udid)
booted = capture("xcrun","simctl","list","devices","booted","--json")
if udid not in booted: run("xcrun","simctl","boot",udid)
run("xcrun","simctl","bootstatus",udid,"-b",timeout=240)
run("xcrun","simctl","ui",udid,"appearance","dark")
run("xcrun","simctl","status_bar",udid,"override","--time","9:41","--dataNetwork","wifi",
    "--wifiMode","active","--wifiBars","3","--batteryState","charged","--batteryLevel","100")
run("xcrun","simctl","install",udid,str(app))
for screen in ["manager","actions","appearance","editor","result"]:
    run("xcrun","simctl","launch","--terminate-running-process",udid,identifier,"--screen",screen)
    time.sleep(4)
    run("xcrun","simctl","io",udid,"screenshot",str(stage/(screen+".png")))
    print("Captured",screen,flush=True)
(stage/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
print("All screenshots captured from compiled SwiftUI views.",flush=True)
