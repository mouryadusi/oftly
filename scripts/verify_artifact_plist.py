#!/usr/bin/env python3
"""Checks the Info.plist of a BUILT iOS artifact against the rules that caused the real TestFlight rejection (Apple error 90474) and a few like it.

    python3 scripts/verify_artifact_plist.py PATH   [--bundle-id com.mouryadusi.oftly]
PATH may be an .ipa, an .xcarchive, an .app folder, or a bare Info.plist. It reads the plist that is actually inside the artifact (binary or XML), never the source files.
Rules:
  * UIDeviceFamily lists 2 (iPad)  ->  UISupportedInterfaceOrientations~ipad (or, if absent, the base key) must contain all four orientations,
    unless UIRequiresFullScreen is true (a deliberate full-screen-only iPad app, which Apple does not hold to the multitasking rule).
  * UIDeviceFamily is [1] only      ->  no iPad rule applies (Apple raises 90474 only for iPad-capable builds).
  * iPhone orientations present and valid; no unresolved $(VARIABLE) left in any value (an unresolved build setting ships as literal text);
    bundle identifier matches --bundle-id when given; CFBundleVersion / CFBundleShortVersionString present.
Exit 0 = all PASS, 1 = a rule failed, 2 = could not read the artifact. This proves what is in the file you give it; it does not prove Apple will accept the upload."""
import argparse, plistlib, re, sys, zipfile
from pathlib import Path

FOUR = {"UIInterfaceOrientationPortrait", "UIInterfaceOrientationPortraitUpsideDown", "UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"}


def load(path: Path):
    """-> (plist dict, description of where it came from)."""
    if path.is_dir():
        if path.suffix == ".xcarchive":
            apps = sorted((path / "Products" / "Applications").glob("*.app"))
            if not apps:
                raise FileNotFoundError("no .app inside Products/Applications of the archive")
            path = apps[0]
        if path.suffix == ".app":
            path = path / "Info.plist"
    if path.suffix == ".ipa":
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n)]
            if len(names) != 1:
                raise FileNotFoundError(f"expected exactly one Payload/<name>.app/Info.plist in the IPA, found {len(names)}")
            return plistlib.loads(z.read(names[0])), f"{path.name}!{names[0]}"
    return plistlib.loads(path.read_bytes()), str(path)


def check(info: dict, bundle_id=None):
    res = []
    def rule(name, ok, detail=""):
        res.append((name, bool(ok), detail))
    fam = info.get("UIDeviceFamily")
    fam = [int(x) for x in fam] if isinstance(fam, list) else None
    rule("UIDeviceFamily is present (Xcode writes it into the built plist)", fam, "missing: this does not look like a built Info.plist")
    phone = info.get("UISupportedInterfaceOrientations")
    rule("iPhone orientations present and valid", isinstance(phone, list) and phone and set(phone) <= FOUR, f"got {phone!r}")
    if fam and 2 in fam:
        pad = info.get("UISupportedInterfaceOrientations~ipad", phone)
        full = info.get("UIRequiresFullScreen") is True
        rule("iPad-capable: all four iPad orientations are declared (or UIRequiresFullScreen is true)", full or (isinstance(pad, list) and FOUR <= set(pad)),
             f"iPad orientations = {pad!r}; missing {sorted(FOUR - set(pad or []))}")
    elif fam:
        rule("iPhone-only build: no iPad orientation rule applies", fam == [1] or 1 in fam, f"UIDeviceFamily={fam}")
    bad = sorted(k for k, v in info.items() if isinstance(v, str) and re.search(r"\$\(|\$\{", v))
    rule("no unresolved $(VARIABLE) in any plist value", not bad, f"unresolved: {bad}")
    rule("CFBundleVersion and CFBundleShortVersionString present", info.get("CFBundleVersion") and info.get("CFBundleShortVersionString"))
    if bundle_id:
        rule(f"CFBundleIdentifier == {bundle_id}", info.get("CFBundleIdentifier") == bundle_id, f"got {info.get('CFBundleIdentifier')!r}")
    return res, {"UIDeviceFamily": fam, "UISupportedInterfaceOrientations": phone, "UISupportedInterfaceOrientations~ipad": info.get("UISupportedInterfaceOrientations~ipad"),
                 "UIRequiresFullScreen": info.get("UIRequiresFullScreen"), "CFBundleIdentifier": info.get("CFBundleIdentifier")}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("path"); ap.add_argument("--bundle-id")
    a = ap.parse_args(argv)
    try:
        info, src = load(Path(a.path).expanduser())
    except Exception as e:
        print(f"cannot read the artifact: {type(e).__name__}: {e}", file=sys.stderr); return 2
    res, facts = check(info, a.bundle_id)
    print(f"Info.plist read from: {src}")
    for k, v in facts.items():
        print(f"  {k}: {v}")
    for name, ok, detail in res:
        print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or not detail else f"   -> {detail}"))
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
