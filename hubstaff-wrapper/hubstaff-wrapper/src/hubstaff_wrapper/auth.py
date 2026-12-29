"""Load and refresh the Hubstaff access token without starting a login flow.

Tokens are never logged. Environment credentials take precedence so a caller
can inject a token without touching the Hubstaff CLI config on disk.
"""

from __future__ import annotations

import os
import subprocess
import time
import tomllib
from pathlib import Path
from typing import Any

from .errors import AuthError

REFRESH_COMMAND = ("hubstaff", "check")
REFRESH_TIMEOUT_SECONDS = 30


def _default_config_path() -> Path:
    """Return the Hubstaff CLI config path, honoring XDG_CONFIG_HOME."""
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "hubstaff" / "config.toml"


def _read_credentials(path: Path) -> tuple[str, float | None]:
    """Return ``(access_token, expires_at)`` from the Hubstaff CLI config.

    ``expires_at`` is ``None`` when the config does not record one; callers
    then treat the token as usable without refreshing it.
    """
    if not path.is_file():
        raise AuthError(
            f"No Hubstaff access token found. Set HUBSTAFF_ACCESS_TOKEN or run "
            f"`hubstaff check` so {path} contains a refreshed access token."
        )
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise AuthError(f"Could not read Hubstaff CLI config at {path}: {exc}") from exc

    auth = data.get("auth")
    if not isinstance(auth, dict):
        auth = {}
    token = str(auth.get("access_token") or "").strip()
    if not token:
        raise AuthError(
            f"Hubstaff CLI config at {path} has no access_token. "
            "Run `hubstaff check` to refresh credentials."
        )

    raw_expires_at: Any = auth.get("expires_at")
    if raw_expires_at is None:
        return token, None
    if isinstance(raw_expires_at, bool) or not isinstance(raw_expires_at, (int, float)):
        raise AuthError(
            f"Hubstaff CLI config at {path} has an invalid expires_at value."
        )
    return token, float(raw_expires_at)


def refresh_access_token(
    config_path: str | Path | None = None,
    *,
    timeout: int = REFRESH_TIMEOUT_SECONDS,
) -> None:
    """Refresh the stored token by running ``hubstaff check``.

    Raises ``AuthError`` with manual recovery steps when the CLI is missing,
    times out, or exits non-zero. The wrapper never opens an interactive
    login flow, so this is the only refresh path.
    """
    path = Path(config_path) if config_path else _default_config_path()
    env = os.environ.copy()
    # The CLI writes back to its config file; a stale env token would mask the refresh.
    env.pop("HUBSTAFF_ACCESS_TOKEN", None)
    try:
        completed = subprocess.run(
            list(REFRESH_COMMAND),
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except FileNotFoundError as exc:
        raise AuthError(
            "Could not refresh the Hubstaff access token because the `hubstaff` "
            "CLI was not found. Install it or set HUBSTAFF_ACCESS_TOKEN."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise AuthError(
            f"Timed out after {timeout}s refreshing the Hubstaff access token "
            f"with `hubstaff check` for {path}. Run `hubstaff check` manually or "
            "set HUBSTAFF_ACCESS_TOKEN."
        ) from exc
    except OSError as exc:
        raise AuthError(
            f"Could not run `hubstaff check` to refresh the Hubstaff access token: {exc}"
        ) from exc
    if completed.returncode != 0:
        raise AuthError(
            "Hubstaff token refresh failed: `hubstaff check` exited with status "
            f"{completed.returncode}. Run `hubstaff check` manually or set "
            "HUBSTAFF_ACCESS_TOKEN."
        )


def load_access_token(
    config_path: str | Path | None = None,
    *,
    now: float | None = None,
    timeout: int = REFRESH_TIMEOUT_SECONDS,
) -> str:
    """Return a usable access token, refreshing the stored one only if expired.

    ``HUBSTAFF_ACCESS_TOKEN`` short-circuits config reads and is never
    refreshed. ``now`` lets callers and tests evaluate expiry deterministically.
    """
    env_token = (os.environ.get("HUBSTAFF_ACCESS_TOKEN") or "").strip()
    if env_token:
        return env_token

    path = Path(config_path) if config_path else _default_config_path()
    token, expires_at = _read_credentials(path)
    if expires_at is None:
        return token

    current = time.time() if now is None else now
    if expires_at > current:
        return token

    refresh_access_token(path, timeout=timeout)
    refreshed_token, refreshed_expires_at = _read_credentials(path)
    if refreshed_expires_at is None or refreshed_expires_at <= current:
        raise AuthError(
            "Hubstaff token refresh did not produce an unexpired access token. "
            "Run `hubstaff check` manually or set HUBSTAFF_ACCESS_TOKEN."
        )
    return refreshed_token
