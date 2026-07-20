import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

import config
from tools import graph_api, media_hosting, token_manager
from tools.vision_tools import ensure_jpeg


logger = logging.getLogger(__name__)

POSTED_LOG_PATH = Path("posted_log.json")


def _extract_hashtags_from_caption(caption: str) -> list[str]:
    """Extract hashtags from a caption string."""
    return [tag.lstrip("#") for tag in re.findall(r"#\w+", caption)]


def _append_posted_log(image_path: str, permalink: str | None = None) -> None:
    """Record a posted image in the posted log."""
    if POSTED_LOG_PATH.exists():
        try:
            posted_log = json.loads(POSTED_LOG_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            posted_log = {}
    else:
        posted_log = {}

    posted_log[image_path] = {
        "posted_at": datetime.now(timezone.utc).isoformat(),
        "permalink": permalink,
    }
    POSTED_LOG_PATH.write_text(json.dumps(posted_log, indent=2), encoding="utf-8")


def get_hashtag_trends(hashtag: str) -> str:
    """
    Fetches recent top post captions and hashtags for a given Instagram
    hashtag using the official Graph API.

    Note: The Graph API limits hashtag searches to 30 unique hashtags
    per 7-day rolling window.

    Args:
        hashtag: The hashtag to analyze, without the # symbol. Example: 'fanart'
    """
    try:
        access_token = token_manager.get_access_token()
        user_id = config.Settings.instagram_user_id

        medias = graph_api.search_hashtag(hashtag, user_id, access_token)

        if not medias:
            return "No recent posts found for this hashtag."

        lines = []
        for media in medias[:10]:  # Limit to 10 results
            caption = (media.get("caption", "") or "").replace("\n", " ")
            short_caption = caption[:100]
            hashtags = ", ".join(_extract_hashtags_from_caption(caption))
            lines.append(f"{short_caption} | hashtags: {hashtags}")

        return "\n".join(lines) if lines else "No recent posts found."
    except graph_api.GraphAPIError as exc:
        logger.error("Graph API error during hashtag search: %s", exc)
        return f"ERROR: {exc}"
    except Exception as exc:
        logger.error("Unexpected error during hashtag search: %s", exc)
        return f"ERROR: {exc}"


def publish_instagram_post(image_path: str, caption: str) -> str:
    """
    Uploads an image to Instagram via the official Graph API.

    The image is first converted to JPEG (if needed), uploaded to imgbb
    for a public URL, then published through the Graph API's container
    workflow.

    Only call this after you have a finalized, optimized caption.

    Args:
        image_path: Absolute or relative path to the image file to upload.
        caption: The full Instagram caption including hashtags and emojis.
    """
    try:
        if config.Settings.dry_run:
            return f"DRY RUN: Would post {image_path} with caption: {caption[:80]}..."

        access_token = token_manager.get_access_token()
        user_id = config.Settings.instagram_user_id

        # Step 1: Ensure image is JPEG (Graph API requirement)
        jpeg_path = ensure_jpeg(image_path)
        logger.info("Image prepared: %s", jpeg_path)

        # Step 2: Upload to imgbb for a public URL
        public_url = media_hosting.upload_to_imgbb(
            jpeg_path, config.Settings.imgbb_api_key
        )
        logger.info("Image hosted at: %s", public_url)

        # Step 3: Publish via Graph API (container -> poll -> publish)
        result = graph_api.publish_photo(
            user_id, access_token, public_url, caption
        )

        # Step 4: Log the posted image
        permalink = result.get("permalink")
        _append_posted_log(image_path, permalink)

        if permalink:
            return f"Posted successfully: {permalink}"
        return f"Posted successfully! Media ID: {result.get('id')}"

    except graph_api.GraphAPIError as exc:
        logger.error("Graph API error during publishing: %s", exc)
        return f"ERROR: {exc}"
    except Exception as exc:
        logger.error("Unexpected error during publishing: %s", exc)
        return f"ERROR: {exc}"
