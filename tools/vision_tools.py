import json
import logging
import tempfile
from pathlib import Path

from PIL import Image


logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_DIMENSION = 512


def encode_image_for_llm(image_path: str) -> Image.Image:
    """Load and resize an image for sending to the LLM's vision input."""
    with Image.open(image_path) as image:
        image = image.convert("RGB")
        image.thumbnail((MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION))
        # Return a copy since we're using a context manager
        return image.copy()


def ensure_jpeg(image_path: str) -> str:
    """
    Ensure an image is in JPEG format (required by Instagram Graph API).

    If the image is already JPEG, returns the original path.
    If the image is PNG or WebP, converts it to JPEG and returns the
    path to the converted file.

    Args:
        image_path: Path to the source image.

    Returns:
        Path to a JPEG image file.
    """
    path = Path(image_path)
    if path.suffix.lower() in {".jpg", ".jpeg"}:
        logger.info("Image is already JPEG: %s", path.name)
        return str(path)

    logger.info("Converting %s to JPEG...", path.name)
    with Image.open(image_path) as img:
        rgb_image = img.convert("RGB")

        # Save to a temp file with .jpg extension in the same directory
        jpeg_path = path.with_suffix(".jpg")
        rgb_image.save(jpeg_path, "JPEG", quality=95)

    logger.info("Converted to JPEG: %s", jpeg_path.name)
    return str(jpeg_path)


def _load_posted_log(posted_log_path: Path) -> dict:
    """Load the posted log from disk."""
    if not posted_log_path.exists():
        posted_log_path.write_text("{}", encoding="utf-8")
        return {}

    try:
        return json.loads(posted_log_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def get_latest_draft(drafts_dir: str, posted_log_path: str) -> str | None:
    """
    Find the most recent unposted image in the drafts directory.

    Args:
        drafts_dir: Path to the drafts directory.
        posted_log_path: Path to the posted log JSON file.

    Returns:
        Path to the latest unposted draft image, or None if all are posted.
    """
    drafts_path = Path(drafts_dir)
    log_path = Path(posted_log_path)

    if not drafts_path.exists():
        drafts_path.mkdir(parents=True, exist_ok=True)

    posted_log = _load_posted_log(log_path)
    posted_paths = {str(Path(path)) for path in posted_log.keys()}

    candidates = [
        path
        for path in drafts_path.iterdir()
        if path.is_file()
        and path.suffix.lower() in IMAGE_EXTENSIONS
        and str(path) not in posted_paths
    ]

    if not candidates:
        return None

    latest = max(candidates, key=lambda path: path.stat().st_mtime)
    return str(latest)
