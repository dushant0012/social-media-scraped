# Plan: Trending dashboard and competitor intelligence

## Short answer

Everything on both lists can be built.
- **Instagram:** already partly working.
- **TikTok and cross-industry trends:** new, but public data and ready-made Apify scrapers cover them.
- **The real limit is Apify credit.** The free $5 a month covers one full sync today. Adding TikTok and cross-industry trends needs the paid Starter plan, about $29 a month.

## What we have today, and the gaps

| Requirement | Today | Gap |
|---|---|---|
| **Priority 2: Trending** | | |
| TikTok trend discovery | Nothing | All of it |
| Instagram trend discovery | Dress reels from 15 hashtags, ranked by views compared with the account's usual, plus trending sounds | Only dress hashtags; no trends outside our niche |
| Cross-industry trending topics | Nothing | All of it |
| Cross-platform monitoring | Instagram only | TikTok, plus Google search interest |
| Trending content in any niche | Nothing (dress niche only) | All of it |
| **Priority 3: Competitors** | | |
| Competitor profile details | Name, website, Instagram handle, followers | Bio, posts count, TikTok profile, growth over time |
| Social account discovery | Instagram handle found from the website | TikTok handle, plus links from the site footer and bio |
| Competitor content listing | Last 12 reels per brand | More history; TikTok videos |
| Content performance tracking | Views, likes, comments per reel | Tracking the same post over time |
| Engagement analytics | Median views, best breakout | Engagement rate, posting frequency, best day and format |
| Best-performing content | Breakout reels on Trending | A "best content" view per competitor |

## Where the data comes from

| Data | Source | Cost |
|---|---|---|
| TikTok trending hashtags, songs, creators and videos, by country and industry | TikTok Creative Center, a public trends site, read through an Apify scraper | ~$0.10–0.30 per run |
| TikTok videos for a hashtag, a song or a profile | Apify TikTok scraper | ~$0.30 per 100 videos |
| Instagram trending content in any niche | Apify hashtag scraper on broad tags (#fyp, #viral, #trending, #grwm, #ootd and others), ranked like the dress reels | ~$0.40 per 300 reels |
| Cross-industry trending topics (what people search for) | Google Trends "trending now" and rising searches, US | Free (Apify scraper ~$0.05 if the free route gets blocked) |
| Competitor TikTok accounts | Website footer links, then a TikTok search by brand name | ~$0.01 per brand |
| Competitor profile and posts | Apify Instagram and TikTok profile scrapers | ~$0.03 per brand per platform |
| Growth and performance over time | A daily or weekly snapshot we store ourselves | Free (our database) |

I'll confirm the exact Apify scraper names and prices with a single test run of each before building.

## What the dashboard will show

### 1. Trending: rebuilt with three views

**Header row:** a platform switch (All, Instagram, TikTok), a scope switch (Dresses only, Everything), the country (US or Iran) and the period.

- **Content.** A reel and video grid from Instagram and TikTok together, each with a small platform label, ranked by how far it beats the account's usual views. TikTok videos play inside the dashboard the same way reels do.
- **Topics.** What's rising right now across industries:
  - TikTok trending hashtags, with how fast each is growing and its industry.
  - Google rising searches.
  - Instagram hashtags gaining reels week on week.

  Each topic has a "fit for us" note written by the AI, for example "Prom season, use this" or "Not relevant".
- **Sounds.** The existing Music page gains TikTok trending songs beside the Instagram sounds, and marks which songs trend on both.

### 2. Competitors: a profile page per brand

The Competitors list stays as cards and a table. Clicking a brand opens its page:
- **Profile:** logo, bio, website, Instagram and TikTok links, followers on each, and growth over 7 and 30 days.
- **Numbers:** posts per week, median views, engagement rate (likes plus comments divided by followers), and best posting day and format.
- **Best content:** their top 6 posts from the last 30 and 90 days, playable.
- **All content:** every scraped post, sortable by views, engagement or date, and filterable by platform.
- **Over time:** a small line chart of followers and median views per week.

### 3. Competitors overview: a comparison table

One row per brand: followers, growth, posts a week, median views, engagement rate and best post. It's sortable, so the team can see who is winning this month.

## Build steps

1. **Check the sources (½ day).** Run each Apify scraper once on 2 brands and 2 hashtags, and confirm the fields and cost.
2. **Data (1½ days).**
   - Add `platform` to reels. TikTok videos become reels with `platform = "tiktok"`.
   - New tables:
     - `trend_topics` (source, topic, industry, growth, country, date)
     - `competitor_snapshots` (brand, platform, followers, posts, date)
   - Add `tt_handle` and `bio` to competitors.
3. **Sync jobs (1½ days).**
   - `tiktok_trends`: Creative Center hashtags, songs and videos.
   - `tiktok_competitors`
   - `ig_trends_broad`: broad hashtags.
   - `google_trends`
   - `snapshot`: daily followers and posts, cheap.
   - TikTok handle discovery added to "Find missing handles".
4. **Trending page (1½ days):** the platform and scope switches and the Content, Topics and Sounds views.
5. **Competitor page and comparison table (2 days).**
6. **The brief uses the new data (½ day).** The AI brief picks from cross-platform trends and the best competitor content.
7. **Check (½ day).** Spot-check 5 brands against Instagram and TikTok, and check the costs over one full sync.

About 8 working days in total. I'd build steps 1–3 for competitors first, because Priority 3 builds on what already works.

## Cost per full sync

| Part | Today | After |
|---|---|---|
| Instagram competitors, hashtags, creators and Iran | ~$4.30 | ~$4.30 |
| TikTok trends, plus 38 competitor TikToks | – | ~$1.50 |
| Instagram broad trends | – | ~$0.40 |
| Google Trends and snapshots | – | ~$0.10 |
| **Total per sync** | **~$4.30** | **~$6.30** |

Weekly syncs come to about $25 a month, which fits the Apify Starter plan ($29). Daily snapshots of followers only cost cents.

## Decisions needed

1. **Apify Starter plan at $29 a month?** Without it, TikTok and cross-industry trends can't run alongside the current syncs.
2. **TikTok country:** US only, or US plus Iran?
3. **Which competitors get TikTok tracking:** all 38, or retail only (20) to save credit?
4. **How often:** a weekly full sync plus daily follower snapshots (recommended), or daily for everything (about 5× the cost)?
