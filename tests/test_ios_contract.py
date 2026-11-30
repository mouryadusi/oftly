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
    # required-reason APIs would need declarations; the app must not use the common ones without them
    src = "\n".join(SWIFT.values())
    assert not re.search(r"UserDefaults|systemUptime|\.creationDate|\.modificationDate|volumeAvailableCapacity|NSFileSystemFreeSize", src)
    assert d["NSPrivacyAccessedAPITypes"] == []


def test_release_config_is_a_placeholder_and_the_app_refuses_it():
    rel = (IOS / "Config" / "Release.xcconfig").read_text()
    assert "REPLACE_WITH" in rel and "http:/" not in rel.replace("https:/", "")        # Release is https only
    assert "REPLACE_WITH" in (IOS / "OFTLY" / "Core" / "APIClient.swift").read_text()
    spec = (IOS / "project.yml").read_text()
    assert "NSAllowsArbitraryLoads" not in spec and "NSCameraUsageDescription" in spec
    assert "NSPhotoLibraryUsageDescription" not in spec                                 # PhotosPicker needs no permission; do not declare unused ones


def test_app_has_no_webview_and_the_icon_is_1024_without_alpha():
    assert not any("WKWebView" in s or "WebView" in s or "SFSafariViewController" in s for s in SWIFT.values())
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
    main = src[src.index("struct MainTabs"):src.index("struct YouView")]
    assert main.count(".tabItem") == 5
