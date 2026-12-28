from __future__ import annotations

import subprocess

import pytest

from hubstaff_wrapper.auth import load_access_token
from hubstaff_wrapper.errors import AuthError


def _write_config(path, token, expires_at):
    expires = "" if expires_at is None else f"expires_at = {expires_at}\n"
    path.write_text(
        f'[auth]\naccess_token = "{token}"\nrefresh_token = "refresh"\n{expires}',
        encoding="utf-8",
    )


def test_unexpired_token_is_used_without_refreshing(tmp_path, monkeypatch):
    monkeypatch.delenv("HUBSTAFF_ACCESS_TOKEN", raising=False)
    config = tmp_path / "config.toml"
    _write_config(config, "current", 1000)

    def fail_run(*args, **kwargs):
        raise AssertionError("refresh should not run")

    monkeypatch.setattr("hubstaff_wrapper.auth.subprocess.run", fail_run)
    assert load_access_token(config, now=900) == "current"


def test_expired_token_refreshes_once_then_stays_idempotent(tmp_path, monkeypatch):
    monkeypatch.delenv("HUBSTAFF_ACCESS_TOKEN", raising=False)
    config = tmp_path / "config.toml"
    _write_config(config, "expired", 900)
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        _write_config(config, "refreshed", 2000)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr("hubstaff_wrapper.auth.subprocess.run", fake_run)
    assert load_access_token(config, now=1000) == "refreshed"
    assert load_access_token(config, now=1001) == "refreshed"
    assert len(calls) == 1
    assert calls[0][0] == ["hubstaff", "check"]
    assert "HUBSTAFF_ACCESS_TOKEN" not in calls[0][1]["env"]


def test_refresh_failure_raises_auth_error(tmp_path, monkeypatch):
    monkeypatch.delenv("HUBSTAFF_ACCESS_TOKEN", raising=False)
    config = tmp_path / "config.toml"
    _write_config(config, "SECRET_TOKEN", 900)

    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "")

    monkeypatch.setattr("hubstaff_wrapper.auth.subprocess.run", fake_run)
    with pytest.raises(AuthError) as excinfo:
        load_access_token(config, now=1000)
    assert "hubstaff check" in str(excinfo.value)
    assert "SECRET_TOKEN" not in str(excinfo.value)


def test_refresh_that_does_not_extend_expiry_raises_auth_error(tmp_path, monkeypatch):
    monkeypatch.delenv("HUBSTAFF_ACCESS_TOKEN", raising=False)
    config = tmp_path / "config.toml"
    _write_config(config, "old", 900)

    def fake_run(args, **kwargs):
        _write_config(config, "still_old", 950)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr("hubstaff_wrapper.auth.subprocess.run", fake_run)
    with pytest.raises(AuthError):
        load_access_token(config, now=1000)


def test_env_token_takes_precedence_without_refreshing(tmp_path, monkeypatch):
    monkeypatch.setenv("HUBSTAFF_ACCESS_TOKEN", "env-token")
    config = tmp_path / "config.toml"
    _write_config(config, "expired", 1)
    monkeypatch.setattr(
        "hubstaff_wrapper.auth.subprocess.run",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("unexpected")),
    )
    assert load_access_token(config, now=1000) == "env-token"
