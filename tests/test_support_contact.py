"""OFTLY_SUPPORT_CONTACT: only a real email address or an https:// link is ever shown to users. Pure config logic: no web stack needed."""
import pytest

from app import config


@pytest.mark.parametrize("value", ["help@example.com", "support.team+oftly@sub.example.org", "https://example.com/contact", "https://example.com/help?x=1"])
def test_valid_contacts_are_accepted(monkeypatch, value):
    monkeypatch.setenv("OFTLY_SUPPORT_CONTACT", value)
    assert config.support_contact() == value


@pytest.mark.parametrize("value", ["", "   ", "javascript:alert(1)", "http://example.com", "not an email", "a@b", "help@example.com <b>", "https://exa mple.com",
                                   'https://example.com/"onmouseover="x', "mailto:help@example.com", "data:text/html,hi", "https://x"])
def test_everything_else_is_ignored_not_shown(monkeypatch, value):
    monkeypatch.setenv("OFTLY_SUPPORT_CONTACT", value)
    assert config.support_contact() == ""


def test_unset_means_no_contact(monkeypatch):
    monkeypatch.delenv("OFTLY_SUPPORT_CONTACT", raising=False)
    assert config.support_contact() == ""
