# Instagram Agent 🤖

An AI-powered autonomous Instagram posting agent that uses Google's Gemini LLM and the **official Instagram Graph API** to create and publish optimized posts.

## How It Works

```
🖼️ Image from drafts/ → 🤖 Gemini LLM analyzes image
     → 📊 Fetches hashtag trends via Graph API
     → 📝 LLM crafts optimized caption
     → 📤 Uploads image to imgbb (public URL)
     → 📱 Publishes to Instagram via Graph API
```

The agent runs an agentic loop where the LLM decides which tools to call and in what order, producing trend-aware captions with relevant hashtags.

## Features

- 🤖 **AI-Generated Captions** — Gemini LLM writes captions based on image analysis + trend data
- 📊 **Hashtag Trend Analysis** — Fetches recent posts for hashtags via official Graph API
- 📸 **Photo Publishing** — Full Graph API container workflow (create → poll → publish)
- 🔒 **ToS Compliant** — Uses only the official Instagram Graph API (zero ban risk)
- 🏠 **Dual LLM Mode** — Works with local models (llama-server) or cloud (Gemini)
- 🛡️ **Safe by Default** — Dry-run mode enabled by default
- 📝 **Post Tracking** — Logs posted images to prevent re-posting
- 🔑 **Permanent Tokens** — Page access tokens that never expire

## Prerequisites

Before using this agent, you need:

1. **Instagram Business or Creator Account** — Personal accounts are not supported by the Graph API
2. **Facebook Page** linked to your Instagram account
3. **Meta Developer App** — Register at [developers.facebook.com](https://developers.facebook.com/)
4. **imgbb API Key** — Free at [api.imgbb.com](https://api.imgbb.com/)
5. **Gemini API Key** (for cloud mode) — Get at [aistudio.google.com](https://aistudio.google.com/)

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Copy the example environment file and fill in your credentials:

```bash
cp .env.example .env
```

Edit `.env` with your values:
- `META_APP_ID` — From your Meta Developer App dashboard
- `META_APP_SECRET` — From your Meta Developer App dashboard
- `INSTAGRAM_USER_ID` — Your Instagram Business Account ID (the setup script will help find this)
- `IMGBB_API_KEY` — From [api.imgbb.com](https://api.imgbb.com/)
- `GEMINI_API_KEY` — Your Google Gemini API key

### 3. Set Up Access Token

Run the interactive setup script to obtain your permanent access token:

```bash
python setup_token.py
```

This will:
1. Guide you to generate a short-lived token in the Graph API Explorer
2. Exchange it for a long-lived User token (~60 days)
3. Convert it to a Page token (**never expires**)
4. Save it to `.token.json`
5. Display your Instagram Business Account ID

### 4. Add Images

Place images in the `drafts/` directory. Supported formats: `.jpg`, `.jpeg`, `.png`, `.webp`

(PNG and WebP images are automatically converted to JPEG before uploading.)

## Usage

### Dry Run (default, safe)

```bash
python main.py
```

With `DRY_RUN=true` (the default), the agent simulates the full workflow without actually posting.

### Live Posting

Set `DRY_RUN=false` in your `.env` file, then run:

```bash
python main.py
```

## Project Structure

```
InstagramAgent/
├── main.py                  # Agent loop entry point
├── config.py                # Configuration & client factory
├── setup_token.py           # One-time OAuth token setup
├── requirements.txt         # Python dependencies
├── .env.example             # Environment variable template
├── .token.json              # Stored access token (gitignored)
├── posted_log.json          # Tracks posted images (gitignored)
├── drafts/                  # Place images here
│   └── your_image.jpg
└── tools/
    ├── graph_api.py         # Instagram Graph API client
    ├── instagram_tools.py   # LLM-callable tools (trends + posting)
    ├── media_hosting.py     # imgbb image upload for public URLs
    ├── token_manager.py     # Access token storage & refresh
    └── vision_tools.py      # Image processing & draft management
```

## Limitations

- **Hashtag queries**: Limited to 30 unique hashtags per 7-day rolling window
- **Image format**: Graph API only accepts JPEG (auto-conversion is handled)
- **Caption length**: Maximum 2,200 characters
- **Publishing cap**: 25 posts per 24 hours via API
- **Media hosting**: Images must be publicly accessible (handled via imgbb)
- **Account type**: Requires Instagram Business or Creator account

## License

MIT
