# TDO Reel Studio

A local dashboard that compares TheDressOutlet's Instagram content with what's trending in the US dress niche, and suggests what to make next.

| Page           | What it shows                                                                                         |
| -------------- | ----------------------------------------------------------------------------------------------------- |
| This week      | Headline from the latest brief, breakout reels, sounds to use, our best reels                         |
| Content brief  | AI-written weekly brief: reel ideas (hook, shot list, sound, caption), what's working, gaps vs trends |
| Our content    | Our reels (top/bottom 20%), our Meta ad creatives (ROAS, hook rate, hold rate), us vs trending        |
| Trending reels | Competitor and hashtag reels ranked by how far they beat their account's usual views                  |
| Trending music | Sounds used most in niche reels, with growth                                                          |
| UGC creators   | Ranked creators to partner with, plus outreach status                                                 |
| Competitors    | The competitor list from the sheet (20 retail, 18 wholesale). Confirm handles here                    |
| Setup & sync   | Key status, Meta token check, hashtag list, run each data refresh                                     |

Full plan: [docs/content-intelligence-plan.md](docs/content-intelligence-plan.md)

## Run locally (Windows)

Double-click `start.bat`, or run the two parts by hand:

```powershell
# backend: http://127.0.0.1:8000
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python run.py

# frontend: http://localhost:5173
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Keys (`backend/.env`)

| Key                                                | Used for                                                                                                                                                                                                        |
| -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `META_ADS_ACCESS_TOKEN`, `META_ADS_ACCOUNT_ID` | Our reels (Graph API) and our ads (Marketing API). The token also needs `instagram_basic`, `instagram_manage_insights` and `pages_read_engagement` to read reels. Use **Setup → Check Meta token** |
| `APIFY_TOKEN`                                    | Competitor reels, hashtag reels, creator profiles                                                                                                                                                               |
| `ANTHROPIC_API_KEY` (or `OPENAI_API_KEY`)      | Reel analysis and the weekly brief                                                                                                                                                                              |

Restart the backend after editing `.env`. Data is stored in `backend/data/tdo_content.db` (SQLite) and thumbnails in `backend/media/`.

## First run order

1. Setup → Check Meta token
2. Competitors → confirm the guessed handles, press **Find missing handles**
3. Setup → **Refresh everything** (our reels, ads, competitors, hashtags, UGC, AI analysis, brief). The first run takes about 15–30 minutes and uses Apify credits.

Set `AUTO_SYNC_ENABLED=true` to refresh everything every day at 06:00 New York time while the backend is running.

## Structure

```
backend/app
  clients/meta.py      Graph API and Marketing API
  clients/apify.py     Instagram scrapers
  services/own.py      our reels and ads sync and scoring
  services/trends.py   competitor and hashtag scraping, breakout score, trending audio, UGC, handle finder
  services/ai.py       reel analysis, comparison, weekly brief (Claude, OpenAI fallback)
  services/jobs.py     background jobs and the full pipeline
  main.py              API
frontend/src           React + Tailwind dashboard
```
