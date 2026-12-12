"""Static guards for the MetricKit diagnostics and the on-device reminder (they check the source text; they are NOT a compile or a device test)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SD = (ROOT / "ios/OFTLY/Core/SystemDiagnostics.swift").read_text()
REM = (ROOT / "ios/OFTLY/Core/DailyReminder.swift").read_text()


def test_diagnostics_stay_on_the_device():
    assert "import MetricKit" in SD and "MXMetricManager.shared.add" in SD
    for forbidden in ("URLSession", "APIClient", "URLRequest", "Sentry", "Crashlytics", "Firebase"):
        assert forbidden not in SD, forbidden
    assert ".completeFileProtection" in SD and "limit: Int = 20" in SD


def test_no_third_party_crash_sdk_in_the_project():
    spec = (ROOT / "ios/project.yml").read_text().lower()
    assert "packages:" not in spec or all(x not in spec for x in ("sentry", "crashlytics", "firebase", "bugsnag", "appcenter"))
    assert not list((ROOT / "ios").glob("**/Package.resolved"))


def test_reminder_is_local_only():
    assert "UNUserNotificationCenter" in REM and "UNCalendarNotificationTrigger" in REM
    for forbidden in ("registerForRemoteNotifications", "URLSession", "APIClient", "aps-environment"):
        assert forbidden not in REM, forbidden
    assert "aps-environment" not in (ROOT / "ios/OFTLY/OFTLY.entitlements").read_text()


def test_settings_exposes_diagnostics_and_reminder():
    s = (ROOT / "ios/OFTLY/Views/SettingsView.swift").read_text()
    assert "DailyReminder" in s and "SystemDiagnostics" in s and 'title: "Diagnostics"' in s
    assert "SystemDiagnostics.shared.start()" in (ROOT / "ios/OFTLY/OFTLYApp.swift").read_text()
