"""Static checks for the iOS app. These do NOT compile or run Swift (no Xcode here). They verify that the app only calls routes
that exist, uses the right methods, ships no secrets, and keeps the privacy manifest and Release config honest."""
import plistlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / "ios"
SWIFT = {p: p.read_text() for p in IOS.rglob("*.swift")}


def routes():
    out = []
    for line in (ROOT / "docs" / "API_DOCUMENTATION.md").read_text().splitlines():
        m = re.match(r"\| (GET|POST|PUT|PATCH|DELETE) \| `([^`]+)` \|", line)
        if m:
            out.append((m.group(1), re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", m.group(2)) + "$")))
    return out


def test_every_api_call_in_the_app_matches_a_real_route_and_method():
    rt = routes()
    assert rt
    api = IOS / "OFTLY" / "Core" / "APIClient.swift"
    found = 0
    for p, src in SWIFT.items():
        if p == api:
            continue
        # a call looks like  .get("/api/..", ..)  .post("/api/..", ..)  .send("DELETE", "/api/..")  .upload("/api/..")  .download("/api/..")
        for m in re.finditer(r'\.(get|post|put|patch|upload|download|imageData)\(\s*"(/[^"]+)"|\.send\(\s*"([A-Z]+)",\s*"(/[^"]+)"', src):
            if m.group(1):
                verb = {"get": "GET", "post": "POST", "put": "PUT", "patch": "PATCH", "upload": "POST", "download": "GET", "imageData": "GET"}[m.group(1)]
                path = m.group(2)
            else:
                verb, path = m.group(3), m.group(4)
            path = re.sub(r"\\\([^)]*\)", "1", path).split("?")[0]
            if path.startswith("/media/"):
                found += 1
                continue
            assert any(v == verb and rx.match(path) for v, rx in rt), f"{p.name}: {verb} {path} is not a backend route"
            found += 1
    assert found >= 15, found


def test_no_secrets_or_third_party_sdks_in_the_ios_project():
    text = "\n".join(SWIFT.values()) + (IOS / "project.yml").read_text()
    assert not re.search(r"(api[_-]?key\s*[:=]|secret\s*[:=]|BEGIN [A-Z ]*PRIVATE|password\s*=\s*\"[^\"]+\")", text, re.I)
    assert "packages:" not in text and "import Firebase" not in text and "import Sentry" not in text     # no third-party SDKs


def test_privacy_manifest_declares_no_tracking_and_matches_the_code():
    d = plistlib.loads((IOS / "OFTLY" / "Resources" / "PrivacyInfo.xcprivacy").read_bytes())
    assert d["NSPrivacyTracking"] is False and d["NSPrivacyTrackingDomains"] == []
    types = {x["NSPrivacyCollectedDataType"] for x in d["NSPrivacyCollectedDataTypes"]}
    assert types == {"NSPrivacyCollectedDataTypeEmailAddress", "NSPrivacyCollectedDataTypeName", "NSPrivacyCollectedDataTypePhotosorVideos", "NSPrivacyCollectedDataTypeOtherUserContent"}
    # required-reason APIs need declarations. UserDefaults (via @AppStorage) is used only for on-device display choices (reason CA92.1);
    # the other common ones must stay unused.
    src = "\n".join(v for k, v in SWIFT.items() if "OFTLYTests" not in str(k) and "OFTLYUITests" not in str(k))
    assert not re.search(r"systemUptime|\.creationDate|\.modificationDate|volumeAvailableCapacity|NSFileSystemFreeSize", src)
    declared = {x["NSPrivacyAccessedAPIType"]: x["NSPrivacyAccessedAPITypeReasons"] for x in d["NSPrivacyAccessedAPITypes"]}
    if re.search(r"UserDefaults|@AppStorage", src):
        assert declared == {"NSPrivacyAccessedAPICategoryUserDefaults": ["CA92.1"]}
    else:
        assert declared == {}


def test_release_config_is_a_placeholder_and_the_app_refuses_it():
    rel = (IOS / "Config" / "Release.xcconfig").read_text()
    # Release points at the live OFTLY server (owner's decision), https only, with no placeholder or unrelated host left in.
    assert "http:/" not in rel.replace("https:/", "") and "oftly.onrender.com" in rel
    assert not re.search(r"REPLACE_WITH|YOUR_WEBSITE|supabase", rel, re.I)
    assert "REPLACE_WITH" in (IOS / "OFTLY" / "Core" / "APIClient.swift").read_text()
    spec = (IOS / "project.yml").read_text()
    assert "NSAllowsArbitraryLoads" not in spec and "NSCameraUsageDescription" in spec
    assert "NSPhotoLibraryUsageDescription" not in spec                                 # PhotosPicker needs no permission; do not declare unused ones


def test_app_has_no_webview_and_the_icon_is_1024_without_alpha():
    # A native app, not a wrapper: no WKWebView anywhere; SFSafariViewController only to show the website's own legal/help pages.
    assert not any("WKWebView" in s or "WebView" in s for s in SWIFT.values())
    assert [p.name for p, s in SWIFT.items() if "SFSafariViewController" in s] == ["ProfileView.swift"]
    from PIL import Image
    im = Image.open(IOS / "OFTLY" / "Resources" / "Assets.xcassets" / "AppIcon.appiconset" / "icon-1024.png")
    assert im.size == (1024, 1024) and im.mode == "RGB"


def test_ios_wardrobe_groups_match_the_server_categories():
    """The Swift section groups must name real category ids and cover every default category in the right section."""
    from app import db
    src = (IOS / "OFTLY" / "Core" / "Models.swift").read_text()
    body = src[src.index("var groups:"):src.index("func grouped")]
    parts = re.split(r"case \.(clothes|shoes|accessories):", body)
    sections = {}
    for name, text in zip(parts[1::2], parts[2::2]):
        sections[name] = set(re.findall(r'"([a-z_]+)"', " ".join(re.findall(r'\("[^"]+", \[([^\]]*)\]\)', text))))
    assert set(sections) == {"clothes", "shoes", "accessories"}
    ids = {cid: (slot, parent) for cid, _l, slot, parent in db.DEFAULT_CATEGORIES}
    for name, group_ids in sections.items():
        for cid in group_ids:
            assert cid in ids, f"Swift {name} group names unknown category {cid}"
    for cid, (slot, _p) in ids.items():
        want = "shoes" if slot == "shoes" else "accessories" if slot in ("bag", "accessory") else "clothes"
        if cid == "accessories":
            want = "accessories"
        assert cid in sections[want], f"{cid} is not in the Swift {want} groups"
    assert not (sections["shoes"] & sections["clothes"])


def test_ios_has_at_most_five_tabs():
    src = (IOS / "OFTLY" / "OFTLYApp.swift").read_text()
    main = src[src.index("struct MainTabs"):]
    assert main.count(".tabItem") == 5
    for name in ("Home", "Closet", "Discover", "Stylist", "You"):          # R4 navigation; Face-Off and Refresh moved under You > Tools (checked below)
        assert f'Label("{name}"' in main
    profile = (IOS / "OFTLY" / "Views" / "ProfileView.swift").read_text()
    for tool in ("FaceOffView()", "RefreshView()"):
        assert tool in profile, f"{tool} must stay reachable from You"
