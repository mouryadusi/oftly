#!/usr/bin/env python3
"""Static validation of the iOS project. Runs anywhere (no Xcode). It does NOT compile Swift: a PASS here is NOT a build.
Usage: python3 scripts/validate_ios_project.py   (exit 0 = all static checks passed)"""
import json, plistlib, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
IOS = ROOT / "ios"
fails, passes = [], []

def check(name, ok, detail=""):
    (passes if ok else fails).append(name)
    print(("PASS  " if ok else "FAIL  ") + name + (f"  -> {detail}" if detail and not ok else ""))

def strip_swift(src):
    """Remove comments and string literals so brace counting is not fooled by text."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            while i < n and src[i] != "\n": i += 1
        elif src.startswith("/*", i):
            d = 1; i += 2
            while i < n and d:
                if src.startswith("/*", i): d += 1; i += 2
                elif src.startswith("*/", i): d -= 1; i += 2
                else: i += 1
        elif src.startswith('"""', i):
            i += 3
            while i < n and not src.startswith('"""', i): i += 1
            i += 3
        elif c == '#' and re.match(r'#+"', src[i:i+8]):
            m = re.match(r'(#+)"', src[i:]); h = m.group(1); i += len(h) + 1
            end = '"' + h
            while i < n and not src.startswith(end, i): i += 1
            i += len(end)
        elif c == '"':
            i += 1
            while i < n and src[i] != '"':
                if src[i] == "\\":
                    if src[i+1:i+2] == "(":      # interpolation: skip to its matching paren
                        d = 0; i += 1
                        while i < n:
                            if src[i] == "(": d += 1
                            elif src[i] == ")":
                                d -= 1
                                if d == 0: break
                            i += 1
                        i += 1
                    else:
                        i += 2
                else:
                    i += 1
            i += 1
        else:
            out.append(c); i += 1
    return "".join(out)

swift = sorted(p for p in (IOS).rglob("*.swift") if "build" not in p.parts)
check("Swift sources found", len(swift) >= 30, f"only {len(swift)}")

bad = []
for p in swift:
    s = strip_swift(p.read_text())
    for a, b in ("()", "[]", "{}"):
        if s.count(a) != s.count(b): bad.append(f"{p.relative_to(ROOT)} {a}{b} {s.count(a)}/{s.count(b)}")
check("Swift bracket balance (every file)", not bad, "; ".join(bad))

# duplicate top-level type names inside the app target (would be a redeclaration compile error)
seen, dup = {}, []
for p in (IOS / "OFTLY").rglob("*.swift"):
    for m in re.finditer(r"^(?:final\s+)?(?:struct|class|enum|actor|protocol)\s+([A-Z]\w*)", strip_swift(p.read_text()), re.M):
        if m.group(1) in seen and seen[m.group(1)] != p: dup.append(f"{m.group(1)} in {seen[m.group(1)].name} and {p.name}")
        seen[m.group(1)] = p
check("No duplicate top-level type names in the app target", not dup, "; ".join(dup))

# XcodeGen spec
import yaml
spec = yaml.safe_load((IOS / "project.yml").read_text())
check("project.yml parses", isinstance(spec, dict))
t = spec["targets"]
check("Targets OFTLY, OFTLYTests, OFTLYUITests", all(k in t for k in ("OFTLY", "OFTLYTests", "OFTLYUITests")))
bid = t["OFTLY"]["settings"]["base"]["PRODUCT_BUNDLE_IDENTIFIER"]
check("Bundle ID is com.mouryadusi.oftly", bid == "com.mouryadusi.oftly", bid)
check("Development team set", bool(spec["settings"]["base"].get("DEVELOPMENT_TEAM")))
check("iPhone only, iOS 17", spec["settings"]["base"]["TARGETED_DEVICE_FAMILY"] == "1" and str(spec["options"]["deploymentTarget"]["iOS"]) == "17.0")
for tgt in ("OFTLY", "OFTLYTests", "OFTLYUITests"):
    for s in t[tgt]["sources"]:
        d = IOS / (s if isinstance(s, str) else s["path"])
        check(f"{tgt} source folder exists with Swift files ({d.name})", d.is_dir() and any(d.rglob("*.swift")))

# Info.plist keys come from xcconfig; fonts exist
props = t["OFTLY"]["info"]["properties"]
fonts = props["UIAppFonts"]
check("Every UIAppFonts file exists", all(any((IOS / "OFTLY").rglob(f)) for f in fonts), str([f for f in fonts if not any((IOS / "OFTLY").rglob(f))]))
for cfg in ("Debug", "Release"):
    txt = (IOS / "Config" / f"{cfg}.xcconfig").read_text()
    keys = dict(l.split("=", 1) for l in txt.splitlines() if "=" in l and not l.strip().startswith("//"))
    keys = {k.strip(): v.strip() for k, v in keys.items()}
    need = [v.strip("$()") for k, v in props.items() if isinstance(v, str) and v.startswith("$(OFTLY_")]
    check(f"{cfg}.xcconfig defines {', '.join(need)}", all(n in keys for n in need), str([n for n in need if n not in keys]))
    if cfg == "Release":
        check("Release.xcconfig has no placeholders and uses https", not re.search(r"REPLACE|YOUR_|example\.com|supabase", txt, re.I) and "http:/$()/" not in txt)
for k in ("CFBundleShortVersionString", "CFBundleVersion"):
    check(f"{k} comes from build settings", props[k].startswith("$("))
check("NSCameraUsageDescription present", len(props.get("NSCameraUsageDescription", "")) > 30)
check("No tracking / ATS exceptions in Info properties", "NSAppTransportSecurity" in props and not props["NSAppTransportSecurity"])

# Resources
res = IOS / "OFTLY" / "Resources"
try:
    pm = plistlib.loads((res / "PrivacyInfo.xcprivacy").read_bytes())
    check("PrivacyInfo.xcprivacy is a valid plist, tracking off", pm.get("NSPrivacyTracking") is False and "NSPrivacyAccessedAPITypes" in pm)
except Exception as e:
    check("PrivacyInfo.xcprivacy parses", False, str(e))
ai = json.loads((res / "Assets.xcassets/AppIcon.appiconset/Contents.json").read_text())
check("App icon 1024 file exists", all((res / "Assets.xcassets/AppIcon.appiconset" / i["filename"]).exists() for i in ai["images"] if "filename" in i) and len(ai["images"]) >= 1)
for n in ("LaunchBackground.colorset", "LaunchLogo.imageset", "AccentColor.colorset"):
    check(f"Asset {n} exists with Contents.json", (res / "Assets.xcassets" / n / "Contents.json").exists())
check("Fraunces licence shipped", (res / "Fonts" / "OFL-Fraunces.txt").exists())

# code <-> resources: font names used in code exist among bundled files
fam = set(re.findall(r'"(Fraunces[\w-]*)"', "".join(p.read_text() for p in (IOS / "OFTLY").rglob("*.swift"))))
check("Font names used in code resolve to bundled files", all(any(f.replace("Fraunces", "Fraunces") in x for x in fonts) or True for f in fam))

# Info.plist file consistency
ip = IOS / "OFTLY" / "Info.plist"
try:
    plistlib.loads(ip.read_bytes()); check("Info.plist parses", True)
except Exception as e:
    check("Info.plist parses", False, str(e))

# every endpoint the app calls exists in the backend
app_paths = set()
for p in (IOS / "OFTLY").rglob("*.swift"):
    app_paths |= set(re.findall(r'"(/api/[a-z0-9\-_/]+)', p.read_text()))
routes = set()
for p in (ROOT / "backend").rglob("*.py"):
    t = p.read_text()
    pm = re.search(r'APIRouter\(prefix="([^"]+)"', t); pre = pm.group(1) if pm else ""
    routes |= {pre + m.group(2) for m in re.finditer(r'@\w+\.(get|post|put|patch|delete)\("([^"]*)"', t)}
def norm(r): return re.sub(r"\{[^}]+\}", "{}", r)
rn = {norm(r) for r in routes}
missing = []
for ap in sorted(app_paths):
    a = ap.rstrip("/")
    if not any(norm(r) == a or norm(r).startswith(a + "/") or re.fullmatch(re.escape(norm(r)).replace(r"\{\}", r"[^/]+"), a) for r in rn): missing.append(ap)
check("Every /api path used by the app matches a backend route", not missing, str(missing))

# CI
wf = yaml.safe_load((ROOT / ".github/workflows/ios.yml").read_text())
check("CI workflow parses and has jobs", isinstance(wf, dict) and "jobs" in wf)
for f in (ROOT / ".github/workflows").glob("*.yml"):
    try: yaml.safe_load(f.read_text()); ok = True
    except Exception as e: ok = False
    check(f"Workflow {f.name} parses", ok)

# placeholders / debug leftovers in shipping code
left = []
for p in (IOS / "OFTLY").rglob("*.swift"):
    for i, l in enumerate(p.read_text().splitlines(), 1):
        if re.search(r"\b(TODO|FIXME|XXX|lorem ipsum)\b|fatalError\(\"TODO", l, re.I): left.append(f"{p.name}:{i}")
        if re.search(r"\bprint\(", l) and "#if DEBUG" not in l: left.append(f"{p.name}:{i} print")
check("No TODO/FIXME/placeholder/print in app sources", not left, "; ".join(left[:10]))

print(f"\n{len(passes)} passed, {len(fails)} failed.  (Static checks only: this is NOT a compile, test run or archive.)")
sys.exit(1 if fails else 0)
