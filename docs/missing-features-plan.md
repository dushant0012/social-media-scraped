# Plan: what's missing from Priority 2 and Priority 3

This covers only what the dashboard doesn't have yet. What already works is listed at the end, for reference.

## Priority 2: Trending dashboard

### 1. TikTok trend discovery (missing entirely)
- **What:** trending TikTok hashtags, songs, creators and videos in the US, with growth over 7 days.
- **Source:** TikTok Creative Center (TikTok's public trends site), read through an Apify scraper. Trending videos from top hashtags come through the Apify TikTok scraper.
- **Build:**
  - `platform` field on reels, so TikTok videos sit beside Instagram reels.
  - New `trend_topics` table: source, topic, type (hashtag, song or creator), industry, growth, country, date.
  - Job `tiktok_trends`.
  - TikTok videos play inside the dashboard, streamed through the backend like reels.
- **Shows on:** Trending, with a TikTok switch, and Music, with TikTok songs.
- **Time and cost:** 1½ days, ~$0.80 per run.

### 2. Instagram trends beyond dresses (missing)
- **What:** fast-rising reels in any niche, not just dress hashtags.
- **Source:** the Apify hashtag scraper on broad tags (#viral, #trending, #grwm, #ootd, #fashion, #reels, #explore), ranked by views against each account's usual.
- **Build:** job `ig_trends_broad`; reels saved with `scope = "general"` so they stay out of the dress breakouts.
- **Shows on:** Trending, with the scope switch set to Everything.
- **Time and cost:** ½ day, ~$0.40 per run.

### 3. Cross-industry trending topics (missing entirely)
- **What:** what people across all industries are talking about and searching for right now.
- **Sources:**
  - Google Trends "trending now" and rising searches (US).
  - TikTok Creative Center hashtags by industry.
  - Instagram hashtags gaining reels week on week, from our own data.
- **Build:**
  - Job `google_trends`, saving into `trend_topics`.
  - An AI pass gives each topic a one-line "fit for TheDressOutlet" note: use, maybe or skip.
- **Shows on:** Trending, in a new **Topics** view.
- **Time and cost:** 1 day, free to $0.05 per run.

### 4. Cross-platform trend monitoring (missing)
- **What:** one place that shows a trend across Instagram, TikTok and Google, and flags trends that appear on more than one.
- **Build:**
  - Topics and sounds are matched across sources by name.
  - A "Trending on 2+ platforms" badge.
  - Weekly history, so rising and falling trends show.
- **Shows on:** Trending (Topics and Sounds), with the platform switch set to All.
- **Time and cost:** 1 day, free (uses the data from items 1–3).

### 5. Trending content in any niche (missing)
- **What:** the best-performing videos this week, whatever the subject.
- **Build:** the Content view with Scope set to Everything, combining items 1 and 2. Sort by breakout, views or newest.
- **Shows on:** Trending, Content view.
- **Time and cost:** ½ day, no extra cost.

## Priority 3: Competitor intelligence

### 6. Fuller competitor profiles (partly missing)
- **Missing today:** bio, post count, profile picture, TikTok profile, and growth over time.
- **Build:**
  - Add `bio`, `profile_pic`, `posts_count` and `tt_handle` to competitors.
  - New `competitor_snapshots` table (brand, platform, followers, posts, date), with a cheap daily job `snapshot`.
- **Time and cost:** 1 day, ~$0.10 per daily snapshot.

### 7. Social account discovery for TikTok (missing)
- **Missing today:** we only find Instagram handles.
- **Build:** "Find missing handles" also finds the TikTok handle, from the website footer first, then a TikTok search by brand name. Each handle needs a Confirm, as Instagram handles do now.
- **Time and cost:** ½ day, ~$0.01 per brand.

### 8. More content per competitor, including TikTok (partly missing)
- **Missing today:** only the last 12 Instagram reels; no TikTok.
- **Build:**
  - Job `tiktok_competitors` (last 20 videos each).
  - Instagram history kept across syncs rather than only the latest 12.
- **Time and cost:** 1 day, ~$0.60 per run for 20 retail brands.

### 9. Performance tracking over time (missing)
- **Missing today:** each post's numbers are a single reading.
- **Build:** a weekly reading of views and likes for posts under 30 days old, so we can see how fast a post grew.
- **Time and cost:** ½ day, included in the sync.

### 10. Engagement analytics (partly missing)
- **Missing today:** engagement rate, posts per week, best day and best format.
- **Build:** calculated from data we already have:
  - engagement rate, as (likes + comments) / followers
  - posts per week
  - best weekday
  - best format, from the AI analysis
- **Time and cost:** ½ day, free.

### 11. Each competitor's best content (partly missing)
- **Missing today:** breakouts appear mixed in on Trending, with no per-brand view.
- **Build:** a page per competitor showing:
  - profile and links
  - growth chart
  - the numbers from item 10
  - top 6 posts over 30 and 90 days
  - all content, sortable

  Plus a **comparison table** with all brands side by side.
- **Time and cost:** 2 days, free.

## Order of work

| Step | Items | Time |
|---|---|---|
| 1 | Test every new scraper once and confirm the fields and cost | ½ day |
| 2 | Competitor profiles, snapshots and engagement (6, 10) | 1½ days |
| 3 | Competitor page, best content and comparison table (11, 9) | 2½ days |
| 4 | TikTok handles and competitor TikToks (7, 8) | 1½ days |
| 5 | TikTok trends and broad Instagram trends (1, 2, 5) | 2½ days |
| 6 | Cross-industry topics and cross-platform view (3, 4) | 2 days |
| 7 | Brief uses the new data, plus a final check | 1 day |

**Total: about 11 working days.** Competitors come first because they build on data we already collect, and most of that work costs no extra credit.

## Cost

- **New syncs:** about $2 per full sync on top of today's ~$4.30, so ~$6.30 in total.
- **Weekly syncs plus daily snapshots:** about $25–28 a month.
- **That needs the Apify Starter plan ($29 a month).** On the free $5, only steps 2 and 3 can run.

## Already working (not in this plan)

- Instagram dress trends from 15 hashtags, ranked against each account's usual views.
- Trending sounds (US and Iran).
- Competitor Instagram handle, followers and last 12 reels, with views, likes and comments.
- Median views and best breakout per brand.
- Instagram handle discovery from the website.
