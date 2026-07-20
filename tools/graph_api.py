import logging
import time

import requests


logger = logging.getLogger(__name__)

GRAPH_API_BASE = "https://graph.instagram.com/v25.0"
FB_GRAPH_API_BASE = "https://graph.facebook.com/v25.0"

# Polling settings for media container readiness
POLL_INTERVAL_SECONDS = 3
POLL_MAX_ATTEMPTS = 30  # 3s × 30 = 90 seconds max wait


class GraphAPIError(Exception):
    """Raised when an Instagram Graph API call fails."""

    def __init__(self, message: str, status_code: int | None = None, error_data: dict | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.error_data = error_data or {}


def _check_response(response: requests.Response) -> dict:
    """Validate an API response and return parsed JSON."""
    try:
        data = response.json()
    except ValueError:
        raise GraphAPIError(
            f"Non-JSON response (HTTP {response.status_code}): {response.text[:200]}",
            status_code=response.status_code,
        )

    if response.status_code == 429:
        raise GraphAPIError(
            "Rate limit exceeded. Please wait before making more requests.",
            status_code=429,
            error_data=data,
        )

    if "error" in data:
        error_info = data["error"]
        raise GraphAPIError(
            f"Graph API error: {error_info.get('message', 'Unknown error')} "
            f"(code: {error_info.get('code')}, subcode: {error_info.get('error_subcode')})",
            status_code=response.status_code,
            error_data=data,
        )

    response.raise_for_status()
    return data


def search_hashtag(hashtag: str, user_id: str, access_token: str) -> list[dict]:
    """
    Search for a hashtag and return recent media data.

    Two-step process:
    1. GET /ig_hashtag_search to find the hashtag ID
    2. GET /{hashtag_id}/recent_media to get recent posts

    Args:
        hashtag: Hashtag to search (without # symbol).
        user_id: Instagram Business Account ID.
        access_token: Valid access token.

    Returns:
        List of media dicts with 'caption' and 'id' fields.
    """
    clean_tag = hashtag.strip().lstrip("#")

    # Step 1: Get hashtag ID
    logger.info("Searching for hashtag: #%s", clean_tag)
    search_url = f"{FB_GRAPH_API_BASE}/ig_hashtag_search"
    search_response = requests.get(
        search_url,
        params={"q": clean_tag, "user_id": user_id, "access_token": access_token},
        timeout=30,
    )
    search_data = _check_response(search_response)

    hashtag_results = search_data.get("data", [])
    if not hashtag_results:
        logger.warning("No results found for hashtag: #%s", clean_tag)
        return []

    hashtag_id = hashtag_results[0]["id"]
    logger.info("Found hashtag ID: %s for #%s", hashtag_id, clean_tag)

    # Step 2: Get recent media for this hashtag
    media_url = f"{FB_GRAPH_API_BASE}/{hashtag_id}/recent_media"
    media_response = requests.get(
        media_url,
        params={
            "user_id": user_id,
            "fields": "id,caption",
            "limit": 10,
            "access_token": access_token,
        },
        timeout=30,
    )
    media_data = _check_response(media_response)

    medias = media_data.get("data", [])
    logger.info("Retrieved %d recent posts for #%s", len(medias), clean_tag)
    return medias


def create_media_container(
    user_id: str,
    access_token: str,
    image_url: str,
    caption: str,
) -> str:
    """
    Create a media container for a photo post.

    Args:
        user_id: Instagram Business Account ID.
        access_token: Valid access token.
        image_url: Publicly accessible URL of the image.
        caption: The post caption (max 2200 characters).

    Returns:
        The container (creation) ID.
    """
    if len(caption) > 2200:
        logger.warning("Caption exceeds 2200 chars — will be truncated by Instagram.")

    url = f"{GRAPH_API_BASE}/{user_id}/media"
    payload = {
        "image_url": image_url,
        "caption": caption,
        "access_token": access_token,
    }

    logger.info("Creating media container...")
    response = requests.post(url, data=payload, timeout=30)
    data = _check_response(response)

    container_id = data.get("id")
    if not container_id:
        raise GraphAPIError(f"No container ID in response: {data}")

    logger.info("Media container created: %s", container_id)
    return container_id


def poll_container_status(container_id: str, access_token: str) -> bool:
    """
    Poll a media container until it's ready for publishing.

    Args:
        container_id: The container ID to poll.
        access_token: Valid access token.

    Returns:
        True if the container is ready (FINISHED).

    Raises:
        GraphAPIError: If the container enters an ERROR state or polling times out.
    """
    url = f"{GRAPH_API_BASE}/{container_id}"

    for attempt in range(1, POLL_MAX_ATTEMPTS + 1):
        response = requests.get(
            url,
            params={"fields": "status_code,status", "access_token": access_token},
            timeout=30,
        )
        data = _check_response(response)
        status = data.get("status_code", "UNKNOWN")

        if status == "FINISHED":
            logger.info("Container %s is ready for publishing.", container_id)
            return True

        if status == "ERROR":
            error_msg = data.get("status", "Unknown error during processing")
            raise GraphAPIError(
                f"Container processing failed: {error_msg}",
                error_data=data,
            )

        logger.info(
            "Container status: %s (attempt %d/%d). Waiting %ds...",
            status, attempt, POLL_MAX_ATTEMPTS, POLL_INTERVAL_SECONDS,
        )
        time.sleep(POLL_INTERVAL_SECONDS)

    raise GraphAPIError(
        f"Container {container_id} did not become ready within "
        f"{POLL_MAX_ATTEMPTS * POLL_INTERVAL_SECONDS} seconds."
    )


def publish_container(user_id: str, container_id: str, access_token: str) -> dict:
    """
    Publish a ready media container to Instagram.

    Args:
        user_id: Instagram Business Account ID.
        container_id: The container ID to publish.
        access_token: Valid access token.

    Returns:
        Dict with the published media 'id'.
    """
    url = f"{GRAPH_API_BASE}/{user_id}/media_publish"
    payload = {
        "creation_id": container_id,
        "access_token": access_token,
    }

    logger.info("Publishing container %s...", container_id)
    response = requests.post(url, data=payload, timeout=30)
    data = _check_response(response)

    media_id = data.get("id")
    logger.info("Published successfully! Media ID: %s", media_id)
    return data


def get_media_permalink(media_id: str, access_token: str) -> str | None:
    """
    Get the permalink for a published media post.

    Args:
        media_id: The published media ID.
        access_token: Valid access token.

    Returns:
        The permalink URL, or None if not available.
    """
    url = f"{GRAPH_API_BASE}/{media_id}"
    response = requests.get(
        url,
        params={"fields": "permalink", "access_token": access_token},
        timeout=30,
    )
    try:
        data = _check_response(response)
        return data.get("permalink")
    except GraphAPIError:
        logger.warning("Could not retrieve permalink for media %s.", media_id)
        return None


def publish_photo(
    user_id: str,
    access_token: str,
    image_url: str,
    caption: str,
) -> dict:
    """
    Full publishing flow: create container → poll → publish → get permalink.

    Args:
        user_id: Instagram Business Account ID.
        access_token: Valid access token.
        image_url: Publicly accessible URL of the image (JPEG).
        caption: The post caption.

    Returns:
        Dict with 'id' and 'permalink' of the published post.
    """
    container_id = create_media_container(user_id, access_token, image_url, caption)
    poll_container_status(container_id, access_token)
    result = publish_container(user_id, container_id, access_token)

    permalink = get_media_permalink(result["id"], access_token)
    result["permalink"] = permalink

    return result
