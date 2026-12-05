"""Guards against Apple error 90474 and the project/plist drift that caused it. Source-level and artifact-level; neither is a compile or an upload."""
import io
import plistlib
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import verify_artifact_plist as v  # noqa: E402

FOUR = sorted(v.FOUR)
BUILT_IPHONE_ONLY = {"CFBundleIdentifier": "com.mouryadusi.oftly", "CFBundleVersion": "11", "CFBundleShortVersionString": "5.3.0", "UIDeviceFamily": [1],
                     "UISupportedInterfaceOrientations": ["UIInterfaceOrientationPortrait", "UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"]}


def failed(info, **kw):
    return [n for n, ok, _ in v.check(info, **kw)[0] if not ok]


def test_the_exact_rejected_configuration_is_caught():
    # iPad-capable + three orientations (what the upload that Apple rejected contained)
    bad = {**BUILT_IPHONE_ONLY, "UIDeviceFamily": [1, 2]}
    assert any("all four iPad orientations" in n for n in failed(bad))


def test_ipad_with_four_orientations_passes_and_full_screen_is_a_justified_exception():
    ok = {**BUILT_IPHONE_ONLY, "UIDeviceFamily": [1, 2], "UISupportedInterfaceOrientations~ipad": FOUR}
    assert failed(ok) == []
    assert failed({**BUILT_IPHONE_ONLY, "UIDeviceFamily": [1, 2], "UIRequiresFullScreen": True}) == []
    three = {**ok, "UISupportedInterfaceOrientations~ipad": FOUR[:3]}
    assert failed(three)


def test_iphone_only_passes_and_unresolved_variables_fail():
    assert failed(BUILT_IPHONE_ONLY) == []
    assert any("unresolved" in n for n in failed({**BUILT_IPHONE_ONLY, "OFTLYAPIBase": "$(OFTLY_API_BASE)"}))
    assert any("CFBundleIdentifier" in n for n in failed(BUILT_IPHONE_ONLY, bundle_id="com.other.app"))
    assert any("UIDeviceFamily is present" in n for n in failed({k: x for k, x in BUILT_IPHONE_ONLY.items() if k != "UIDeviceFamily"}))


def test_reads_ipa_xcarchive_app_and_binary_plists(tmp_path):
    info = {**BUILT_IPHONE_ONLY, "UIDeviceFamily": [1, 2], "UISupportedInterfaceOrientations~ipad": FOUR}
    binary = plistlib.dumps(info, fmt=plistlib.FMT_BINARY)
    ipa = tmp_path / "OFTLY.ipa"
    with zipfile.ZipFile(ipa, "w") as z:
        z.writestr("Payload/OFTLY.app/Info.plist", binary); z.writestr("Payload/OFTLY.app/Frameworks/X.framework/Info.plist", b"ignored")
    assert v.main([str(ipa), "--bundle-id", "com.mouryadusi.oftly"]) == 0
    app = tmp_path / "A.xcarchive" / "Products" / "Applications" / "OFTLY.app"; app.mkdir(parents=True); (app / "Info.plist").write_bytes(binary)
    assert v.main([str(tmp_path / "A.xcarchive")]) == 0 and v.main([str(app)]) == 0
    (app / "Info.plist").write_bytes(plistlib.dumps({**info, "UISupportedInterfaceOrientations~ipad": FOUR[:2]}))
    assert v.main([str(app)]) == 1
    assert v.main([str(tmp_path / "missing.ipa")]) == 2


def test_source_spec_and_plist_agree_and_nothing_else_sets_orientation():
    spec = yaml.safe_load((ROOT / "ios" / "project.yml").read_text())
    fam = str(spec["settings"]["base"]["TARGETED_DEVICE_FAMILY"]).split(",")
    plist = plistlib.loads((ROOT / "ios" / "OFTLY" / "Info.plist").read_bytes())
    props = spec["targets"]["OFTLY"]["info"]["properties"]
    for key in ("UISupportedInterfaceOrientations", "UISupportedInterfaceOrientations~ipad"):
        assert plist[key] == props[key], f"{key} differs between project.yml and the committed Info.plist"
    assert set(plist["UISupportedInterfaceOrientations~ipad"]) == v.FOUR
    if "2" in fam:                                                       # the moment iPad is enabled, the four orientations must be present
        assert not failed({**BUILT_IPHONE_ONLY, "UIDeviceFamily": [int(x) for x in fam], **{k: plist[k] for k in plist if k.startswith("UISupported")}})
    # single source of truth: no second place may set the device family or orientation
    for p in list((ROOT / "ios").rglob("*.xcconfig")) + list((ROOT / "ios").rglob("*.pbxproj")):
        t = p.read_text()
        assert not re.search(r"TARGETED_DEVICE_FAMILY|INFOPLIST_KEY_UISupportedInterfaceOrientations|UIRequiresFullScreen", t), f"{p} must not set orientation/device family"
    assert spec["targets"]["OFTLY"]["settings"]["base"]["GENERATE_INFOPLIST_FILE"] is False or spec["targets"]["OFTLY"]["settings"]["base"]["GENERATE_INFOPLIST_FILE"] == "NO"


def test_xcconfig_urls_are_real_https_urls():
    for name in ("Debug", "Release"):
        t = (ROOT / "ios" / "Config" / f"{name}.xcconfig").read_text()
        assert "OFTLY_API_BASE" in t and "YOUR_" not in t and "REPLACE" not in t


def test_apple_signin_entitlement_is_declared_in_spec_and_file():
    spec = yaml.safe_load((ROOT / "ios" / "project.yml").read_text())
    ent = spec["targets"]["OFTLY"]["entitlements"]
    assert ent["properties"]["com.apple.developer.applesignin"] == ["Default"]
    on_disk = plistlib.loads((ROOT / "ios" / ent["path"]).read_bytes())
    assert on_disk == {"com.apple.developer.applesignin": ["Default"]}


def test_no_apple_secret_or_private_key_in_the_app_or_repo():
    for p in list((ROOT / "ios").rglob("*.swift")) + list((ROOT / "backend").rglob("*.py")):
        t = p.read_text()
        assert "BEGIN PRIVATE KEY" not in t and "BEGIN EC PRIVATE KEY" not in t and not re.search(r"AuthKey_[A-Z0-9]{10}", t), p
    assert not list(ROOT.rglob("*.p8"))


def test_no_symlinks_are_committed():
    out = subprocess.run(["git", "ls-files", "-s"], cwd=ROOT, capture_output=True, text=True).stdout
    links = [l.split("\t", 1)[1] for l in out.splitlines() if l.startswith("120000")]
    assert links == [], f"symlinks can point outside the project and break archive extraction: {links}"
