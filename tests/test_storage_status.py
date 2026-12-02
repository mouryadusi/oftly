"""Durability detection for the data folder (pure config logic: no web stack needed)."""
import os

from app import config


def _env(monkeypatch, tmp_path, **kw):
    monkeypatch.setenv("OFTLY_DATA", str(tmp_path))
    for k in ("OFTLY_STORAGE_PERSISTENT", "OFTLY_REQUIRE_PERSISTENT_STORAGE", *config.HOSTED_ENV_MARKERS):
        monkeypatch.delenv(k, raising=False)
    for k, v in kw.items():
        monkeypatch.setenv(k, v)


def test_local_folder_is_not_warned_about(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path)
    assert config.storage_status()["state"] == "local" and config.storage_ok()


def test_hosted_platform_without_a_mount_is_unverified(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path, RENDER="true")
    monkeypatch.setattr(os.path, "ismount", lambda p: False)
    s = config.storage_status()
    assert s["state"] == "unverified" and s["hosted"] and not s["mounted"]


def test_a_mounted_disk_is_persistent(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path, RENDER="true")
    monkeypatch.setattr(os.path, "ismount", lambda p: True)
    assert config.storage_status()["state"] == "persistent"


def test_operator_can_confirm_durable_storage(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path, RENDER="true", OFTLY_STORAGE_PERSISTENT="1")
    monkeypatch.setattr(os.path, "ismount", lambda p: False)
    assert config.storage_status()["state"] == "persistent"


def test_require_flag_fails_readiness_until_durable(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path, OFTLY_REQUIRE_PERSISTENT_STORAGE="1")
    monkeypatch.setattr(os.path, "ismount", lambda p: False)
    assert not config.storage_ok()                       # even locally, when the operator demands durability
    monkeypatch.setenv("OFTLY_STORAGE_PERSISTENT", "1")
    assert config.storage_ok()


def test_unverified_is_ok_by_default_so_a_deploy_never_goes_down_because_of_a_warning(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path, RENDER="true")
    monkeypatch.setattr(os.path, "ismount", lambda p: False)
    assert config.storage_ok()
