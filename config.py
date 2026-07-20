from dataclasses import dataclass
import logging
import os

from dotenv import load_dotenv
from google import genai


load_dotenv()
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AppSettings:
    """Application settings loaded from environment variables."""

    model: str
    max_tokens: int
    dry_run: bool
    meta_app_id: str
    meta_app_secret: str
    instagram_user_id: str
    imgbb_api_key: str


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _mode() -> str:
    return os.getenv("MODE", "LOCAL").strip().upper()


def _build_settings() -> AppSettings:
    mode = _mode()
    model = (
        os.getenv("LOCAL_MODEL")
        if mode == "LOCAL"
        else os.getenv("CLOUD_MODEL", "gemini-2.5-flash")
    )
    max_tokens = 512 if mode == "LOCAL" else 2048

    return AppSettings(
        model=model or "",
        max_tokens=max_tokens,
        dry_run=_env_bool("DRY_RUN", True),
        meta_app_id=os.getenv("META_APP_ID", ""),
        meta_app_secret=os.getenv("META_APP_SECRET", ""),
        instagram_user_id=os.getenv("INSTAGRAM_USER_ID", ""),
        imgbb_api_key=os.getenv("IMGBB_API_KEY", ""),
    )


Settings = _build_settings()


def get_client() -> genai.Client:
    """Create and return a Google GenAI client based on the current mode."""
    mode = _mode()
    if mode == "LOCAL":
        return genai.Client(
            api_key=os.getenv("LOCAL_API_KEY", "local"),
            http_options={"base_url": os.getenv("LOCAL_BASE_URL")},
        )

    return genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def validate_config() -> None:
    """Validate that all required environment variables are set."""
    mode = _mode()
    if mode not in {"LOCAL", "CLOUD"}:
        raise ValueError("MODE must be either LOCAL or CLOUD.")

    required = {
        "LOCAL": ["LOCAL_BASE_URL", "LOCAL_API_KEY", "LOCAL_MODEL"],
        "CLOUD": ["GEMINI_API_KEY"],
    }[mode]
    required += ["META_APP_ID", "META_APP_SECRET", "INSTAGRAM_USER_ID", "IMGBB_API_KEY"]

    missing = [name for name in required if not os.getenv(name)]
    if missing:
        names = ", ".join(missing)
        raise ValueError(f"Missing required environment variables: {names}")

    settings = _build_settings()
    logger.info("Instagram Agent configuration:")
    logger.info("  Mode: %s", mode)
    logger.info("  Model: %s", settings.model)
    logger.info("  Max tokens: %s", settings.max_tokens)
    logger.info("  Dry run: %s", settings.dry_run)
    logger.info("  Instagram User ID: %s", settings.instagram_user_id)
