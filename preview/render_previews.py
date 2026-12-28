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

def capture(*args, timeout=90):
    print("Reading", " ".join(args), flush=True)
    return subprocess.check_output(args, text=True, timeout=timeout)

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
run("xcrun","simctl","boot",udid,timeout=120)
developer = Path(capture("xcode-select","-p"))
simulator = developer / "Applications/Simulator.app"
if simulator.exists():
    run("open",str(simulator),"--args","-CurrentDeviceUDID",udid,timeout=30)
run("xcrun","simctl","bootstatus",udid,"-b",timeout=360)
run("xcrun","simctl","install",udid,str(app),timeout=120)
data=Path(capture("xcrun","simctl","get_app_container",udid,identifier,"data",timeout=120).strip())/"Documents"
run("xcrun","simctl","launch","--terminate-running-process",udid,identifier,"--screen","all",timeout=120)
deadline=time.monotonic()+240
while time.monotonic()<deadline:
    if (data/"error.txt").exists():
        raise RuntimeError((data/"error.txt").read_text())
    if (data/"complete.txt").exists(): break
    time.sleep(2)
else: raise RuntimeError("Preview app did not finish its captures")
for screen in ["manager","actions","appearance","editor","result"]:
    target=stage/(screen+".png")
    shutil.copyfile(data/(screen+".png"),target)
    assert target.read_bytes()[:8]==b"\x89PNG\r\n\x1a\n"
    print("Captured",screen,flush=True)
manifest["capture_method"]="UIWindow.drawHierarchy on the real simulator"
(stage/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
print("All screenshots captured from compiled SwiftUI views.",flush=True)
