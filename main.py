import io
import json
import logging
import sys
import time
from pathlib import Path

# Force UTF-8 encoding for Windows console to prevent emoji print errors
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from google import genai
from google.genai import types

import config
from tools.instagram_tools import get_hashtag_trends, publish_instagram_post
from tools.vision_tools import encode_image_for_llm, get_latest_draft
from tools.token_manager import get_access_token


logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You are an autonomous Instagram manager powered by the official Instagram
Graph API. You have access to tools that let you analyze trending hashtags
and publish posts to Instagram.

When given a task:
1. Gather trend data first using get_hashtag_trends.
2. Describe the image you are shown.
3. Write an optimized caption using trend insights (max 2200 characters).
4. Publish the post using publish_instagram_post.

Important constraints:
- Always call tools in a logical order. Never skip trend analysis before
  writing a caption.
- Hashtag searches are limited to 30 unique hashtags per 7-day window.
  Be strategic about which hashtags you query.
- The Graph API only supports JPEG images. The system handles conversion
  automatically.
- Captions are limited to 2200 characters including hashtags.
""".strip()

MAX_ITERATIONS = 10
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 5

TOOL_FUNCTIONS = {
    "get_hashtag_trends": get_hashtag_trends,
    "publish_instagram_post": publish_instagram_post,
}


def _extract_image_path(user_command: str) -> str | None:
    """Extract an image path from the user command string."""
    marker = "I have an image ready at "
    if marker not in user_command:
        return None
    remainder = user_command.split(marker, 1)[1]
    if ". Analyze" in remainder:
        return remainder.split(". Analyze", 1)[0].strip()
    return remainder.strip()


def _create_chat_completion(client, contents: list):
    """Send a request to the LLM with retry logic."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info("Sending LLM request, attempt %s.", attempt)
            return client.models.generate_content(
                model=config.Settings.model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    tools=[get_hashtag_trends, publish_instagram_post],
                    max_output_tokens=config.Settings.max_tokens,
                ),
            )
        except Exception as exc:
            if attempt == MAX_RETRIES:
                raise
            logger.warning(
                "LLM request failed on attempt %s: %s. Retrying in %ss.",
                attempt,
                exc,
                RETRY_BACKOFF_SECONDS,
            )
            time.sleep(RETRY_BACKOFF_SECONDS)


def _dispatch_tool(tool_name: str, arguments: dict) -> str:
    """Execute a tool function by name with the given arguments."""
    tool_function = TOOL_FUNCTIONS.get(tool_name)
    if not tool_function:
        return f"ERROR: Unknown tool '{tool_name}'."
    return str(tool_function(**arguments))


def run_agent(user_command: str):
    """Run the autonomous Instagram posting agent."""
    client = config.get_client()
    image_path = _extract_image_path(user_command) or get_latest_draft(
        "drafts", "posted_log.json"
    )
    if not image_path:
        raise ValueError(
            "No image path found in command and no unposted draft exists."
        )

    image = encode_image_for_llm(image_path)

    # Convert PIL Image to bytes for the GenAI SDK
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    image_bytes = buffer.getvalue()

    contents = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                types.Part.from_text(text=user_command),
            ],
        )
    ]

    for iteration in range(1, MAX_ITERATIONS + 1):
        logger.info("Starting agent iteration %s.", iteration)
        response = _create_chat_completion(client, contents)

        if response.candidates and response.candidates[0].content:
            contents.append(response.candidates[0].content)

        if response.function_calls:
            tool_responses = []
            for function_call in response.function_calls:
                tool_name = function_call.name
                arguments = function_call.args
                logger.info("Tool called: %s.", tool_name)
                result_str = _dispatch_tool(tool_name, arguments)
                logger.info("Tool result received from %s.", tool_name)
                tool_responses.append(
                    types.Part.from_function_response(
                        name=tool_name,
                        response={"result": result_str},
                    )
                )
            contents.append(
                types.Content(role="user", parts=tool_responses)
            )
            continue

        if response.text:
            print(response.text)
        break
    else:
        logger.error("Agent stopped after reaching max iterations.")


if __name__ == "__main__":
    config.validate_config()

    # Validate access token at startup
    try:
        get_access_token()
        logger.info("Access token validated.")
    except ValueError as exc:
        print(f"\n Token error: {exc}")
        print("Run 'python setup_token.py' to set up your access token.")
        exit(1)

    drafts_dir = Path("drafts")
    posted_log = Path("posted_log.json")

    image_path = get_latest_draft(str(drafts_dir), str(posted_log))
    if not image_path:
        print("No unposted drafts found in drafts/. Add an image and try again.")
        exit(0)

    user_command = (
        f"I have an image ready at {image_path}. "
        "Analyze it, find what's trending in #fanart and #digitalart, "
        "then post it with an optimized caption including relevant "
        "hashtags and emojis."
    )
    run_agent(user_command)
