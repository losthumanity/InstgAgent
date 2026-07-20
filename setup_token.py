"""
Instagram Graph API — Token Setup Helper

Run this script once to obtain a long-lived (never-expiring) Page access
token for the Instagram Graph API.

Flow:
  1. You generate a short-lived User access token in the Graph API Explorer.
  2. This script exchanges it for a long-lived User token (~60 days).
  3. This script then gets a Page access token (NEVER EXPIRES).
  4. The token is saved to .token.json for the agent to use.

Usage:
    python setup_token.py
"""

import sys
import os

from dotenv import load_dotenv

load_dotenv()


def main():
    print("="*60)
    print("  Instagram Graph API — Token Setup")
    print("="*60)
    print()

    # Check required env vars
    app_id = os.getenv("META_APP_ID", "")
    app_secret = os.getenv("META_APP_SECRET", "")

    if not app_id or not app_secret:
        print("ERROR: META_APP_ID and META_APP_SECRET must be set in .env")
        print("Get these from: https://developers.facebook.com/apps/")
        sys.exit(1)

    print("Step 1: Get a short-lived User Access Token")
    print("-" * 45)
    print()
    print("Open the Graph API Explorer in your browser:")
    print("  https://developers.facebook.com/tools/explorer/")
    print()
    print("Configure it as follows:")
    print(f"  1. Select your app: (App ID: {app_id})")
    print("  2. Click 'Generate Access Token'")
    print("  3. Grant the following permissions:")
    print("     - pages_show_list")
    print("     - pages_read_engagement")
    print("     - instagram_basic")
    print("     - instagram_content_publish")
    print("     - instagram_manage_comments (optional)")
    print("  4. Copy the generated access token")
    print()

    short_lived_token = input("Paste your short-lived token here: ").strip()
    if not short_lived_token:
        print("No token provided. Exiting.")
        sys.exit(1)

    # Import here so the script's help text prints without dependencies
    from tools.token_manager import (
        exchange_for_long_lived_token,
        get_page_access_token,
        save_page_token,
        save_user_token,
    )

    # Step 2: Exchange for long-lived user token
    print()
    print("Step 2: Exchanging for long-lived User token...")
    print("-" * 45)
    try:
        ll_data = exchange_for_long_lived_token(
            short_lived_token, app_id, app_secret
        )
        ll_token = ll_data["access_token"]
        expires_in = ll_data.get("expires_in", 0)
        print(f"  Long-lived User token obtained (expires in {expires_in // 86400} days).")
    except Exception as exc:
        print(f"ERROR: Failed to exchange token: {exc}")
        print("Make sure your short-lived token is valid and not expired.")
        sys.exit(1)

    # Step 3: Get Page access token (never expires)
    print()
    print("Step 3: Getting Page access token (never expires)...")
    print("-" * 45)
    try:
        page_data = get_page_access_token(ll_token)
        print(f"  Page: {page_data.get('name')}")
        print(f"  Page ID: {page_data.get('id')}")
        print("  Token type: PERMANENT (never expires)")
    except Exception as exc:
        print(f"ERROR: Failed to get Page token: {exc}")
        print("Make sure your Instagram Business account is linked to a Facebook Page.")
        print()
        print("Saving the long-lived User token instead (expires in ~60 days).")
        save_user_token(ll_token, expires_in)
        print("  Saved to .token.json")
        print("  You'll need to refresh this token before it expires.")
        sys.exit(0)

    # Step 4: Save the Page token
    save_page_token(page_data)
    print()
    print("Step 4: Finding your Instagram Business Account ID...")
    print("-" * 45)

    # Try to find the IG Business Account ID linked to this page
    try:
        import requests
        page_id = page_data["id"]
        page_token = page_data["access_token"]
        url = f"https://graph.facebook.com/v25.0/{page_id}"
        params = {
            "fields": "instagram_business_account",
            "access_token": page_token,
        }
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        ig_data = response.json()
        ig_account = ig_data.get("instagram_business_account", {})
        ig_user_id = ig_account.get("id")

        if ig_user_id:
            print(f"  Instagram Business Account ID: {ig_user_id}")
            print()
            print(f"  Set this in your .env file:")
            print(f"  INSTAGRAM_USER_ID={ig_user_id}")
        else:
            print("  Could not find linked Instagram Business Account.")
            print("  Make sure your Instagram account is linked to this Facebook Page.")
    except Exception as exc:
        print(f"  Could not auto-detect IG account ID: {exc}")
        print("  You can find it manually via the Graph API Explorer:")
        print("  GET /{page-id}?fields=instagram_business_account")

    print()
    print("=" * 60)
    print("  Setup complete!")
    print("=" * 60)
    print()
    print("Your token is saved in .token.json")
    print("You can now run the agent with: python main.py")
    print()


if __name__ == "__main__":
    main()
