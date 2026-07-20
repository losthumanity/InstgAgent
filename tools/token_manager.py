import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import requests


logger = logging.getLogger(__name__)

TOKEN_FILE = Path(".token.json")
GRAPH_API_BASE = "https://graph.facebook.com/v25.0"


def _load_token_data() -> dict:
    """Load stored token data from .token.json."""
    if not TOKEN_FILE.exists():
        return {}
    try:
        return json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Failed to read token file: %s", exc)
        return {}


def _save_token_data(data: dict) -> None:
    """Persist token data to .token.json."""
    TOKEN_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    logger.info("Token data saved to %s", TOKEN_FILE)


def get_access_token() -> str:
    """Retrieve the stored access token. Raises if not found."""
    data = _load_token_data()
    token = data.get("access_token")
    if not token:
        raise ValueError(
            "No access token found. Run 'python setup_token.py' first to "
            "complete the OAuth flow and generate your token."
        )

    token_type = data.get("token_type", "unknown")
    logger.info("Loaded %s access token.", token_type)

    # If it's a page token, it never expires
    if token_type == "page":
        logger.info("Page token loaded — does not expire.")
        return token

    # For user tokens, check expiry
    expires_at = data.get("expires_at")
    if expires_at:
        expiry = datetime.fromisoformat(expires_at)
        remaining = expiry - datetime.now(timezone.utc)
        if remaining.total_seconds() <= 0:
            raise ValueError(
                "Access token has expired. Run 'python setup_token.py' to "
                "generate a new token."
            )
        days_left = remaining.days
        if days_left < 7:
            logger.warning(
                "Access token expires in %s days! Consider refreshing.", days_left
            )
        else:
            logger.info("Access token valid for %s more days.", days_left)

    return token


def exchange_for_long_lived_token(
    short_lived_token: str, app_id: str, app_secret: str
) -> dict:
    """
    Exchange a short-lived User token for a long-lived User token (~60 days).

    Returns dict with 'access_token' and 'expires_in' (seconds).
    """
    url = f"{GRAPH_API_BASE}/oauth/access_token"
    params = {
        "grant_type": "fb_exchange_token",
        "client_id": app_id,
        "client_secret": app_secret,
        "fb_exchange_token": short_lived_token,
    }

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()

    if "access_token" not in data:
        raise ValueError(f"Token exchange failed: {data}")

    logger.info(
        "Exchanged for long-lived user token (expires in %s seconds).",
        data.get("expires_in", "unknown"),
    )
    return data


def get_page_access_token(long_lived_user_token: str) -> dict:
    """
    Get a long-lived Page access token (NEVER EXPIRES) from a long-lived
    User access token.

    Returns dict with the first page's 'access_token', 'name', and 'id'.
    """
    url = f"{GRAPH_API_BASE}/me/accounts"
    params = {
        "access_token": long_lived_user_token,
    }

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()

    pages = data.get("data", [])
    if not pages:
        raise ValueError(
            "No Facebook Pages found. Make sure your Instagram Business "
            "account is linked to a Facebook Page and you have a role on it."
        )

    # Return the first page (most users will have one)
    page = pages[0]
    logger.info(
        "Got page token for '%s' (ID: %s) — this token never expires.",
        page.get("name"),
        page.get("id"),
    )
    return page


def save_page_token(page_data: dict) -> None:
    """
    Save a long-lived Page access token to .token.json.
    Page tokens do not expire.
    """
    token_data = {
        "access_token": page_data["access_token"],
        "token_type": "page",
        "page_name": page_data.get("name", ""),
        "page_id": page_data.get("id", ""),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "note": "Page tokens do not expire unless permissions are revoked.",
    }
    _save_token_data(token_data)


def save_user_token(token: str, expires_in: int) -> None:
    """
    Save a long-lived User access token to .token.json.
    Includes expiry timestamp.
    """
    expires_at = datetime.now(timezone.utc).timestamp() + expires_in
    token_data = {
        "access_token": token,
        "token_type": "user",
        "expires_at": datetime.fromtimestamp(expires_at, tz=timezone.utc).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _save_token_data(token_data)
