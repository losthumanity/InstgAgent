import base64
import logging
from pathlib import Path

import requests


logger = logging.getLogger(__name__)

IMGBB_UPLOAD_URL = "https://api.imgbb.com/1/upload"


def upload_to_imgbb(image_path: str, api_key: str) -> str:
    """
    Upload a local image to imgbb and return the public URL.

    The Instagram Graph API requires media to be hosted at a publicly
    accessible URL. This function handles that by uploading to imgbb's
    free image hosting service.

    Args:
        image_path: Path to the local image file (must be JPEG).
        api_key: imgbb API key.

    Returns:
        The public URL of the uploaded image.

    Raises:
        ValueError: If the upload fails.
        FileNotFoundError: If the image file doesn't exist.
    """
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    image_data = base64.b64encode(path.read_bytes()).decode("utf-8")

    payload = {
        "key": api_key,
        "image": image_data,
        "name": path.stem,
    }

    logger.info("Uploading '%s' to imgbb...", path.name)
    response = requests.post(IMGBB_UPLOAD_URL, data=payload, timeout=60)
    response.raise_for_status()

    result = response.json()
    if not result.get("success"):
        raise ValueError(f"imgbb upload failed: {result}")

    public_url = result["data"]["url"]
    logger.info("Image uploaded successfully: %s", public_url)
    return public_url
