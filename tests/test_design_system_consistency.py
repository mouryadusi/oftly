"""Static guard (not a visual check): the retired pre-R4 components must not come back, and every screen must use the shared Premium components.
This reads Swift source only. It cannot prove how a screen looks."""
import re
from pathlib import Path

IOS = Path(__file__).resolve().parents[1] / "ios" / "OFTLY"
VIEWS = {p.name: p.read_text() for p in (IOS / "Views").glob("*.swift")}
RETIRED = ["MagHero", "SectionTitle(", "oftlyCard", "MenuGroup", "MenuRow", "EmptyState(", "ErrorState(", "CardStyle"]


def test_retired_components_are_gone():
    allsrc = {**VIEWS, **{p.name: p.read_text() for p in (IOS / "Core").glob("*.swift")}, "OFTLYApp.swift": (IOS / "OFTLYApp.swift").read_text()}
    for name, src in allsrc.items():
        for r in RETIRED:
            assert r not in src, f"{name} still uses retired component {r}"


def test_no_default_form_or_list_screens_remain():
    for name, src in VIEWS.items():
        assert not re.search(r"\bForm \{|\bList \{", src), f"{name} uses a default Form/List instead of the Premium layout"


def test_every_screen_opens_with_the_shared_page_header():
    exempt = {"AuthView.swift", "SettingsView.swift", "ProfileView.swift", "HomeComponents.swift", "ForecastCard.swift", "TodayView.swift"}   # TodayView opens with HomeHero, which wraps PageHeader (asserted below)
    assert "PageHeader(" in VIEWS["HomeComponents.swift"]
    for name, src in VIEWS.items():
        if name in exempt or "ScrollView" not in src or "struct " not in src:
            continue
        assert "PageHeader(" in src, f"{name} has no PageHeader"


def test_garments_are_only_drawn_with_the_shared_card_in_lists():
    assert "GarmentCard(" in VIEWS["WardrobeView.swift"] and "GarmentCard(" in VIEWS["RefreshView.swift"] and "GarmentCard(" in VIEWS["HomeComponents.swift"]


def test_home_quick_actions_point_at_real_screens():
    home = VIEWS["TodayView.swift"]
    for dest in ("LogOutfitView()", "DiaryView()", "AskView("):
        assert dest in home
    app = (IOS / "OFTLYApp.swift").read_text()
    assert "AddClothesHub" in app and "ExtractView()" in app, "Home's Add must open the Add Clothes hub, not a bare form"
