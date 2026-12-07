# Creator Shortlist: implementation plan

Goal: turn the boss's creator brief into a dashboard page that lists creators in priority order, with every field the boss asked for, backed by real Instagram numbers.

Inputs: `creator_shortlist.csv` and `dress_creator_list_v2.csv` (from the research bot), 42 unique creators after merging.

## Boss's rules this has to follow

- **List A (first):** Iranian creators living outside Iran. Country order: US, Canada, UK, Europe, UAE, Turkey.
- **Iranian check:** Farsi in captions or bio, an Iranian name, or Farsi comments.
- **Nobody based in Iran.**
- **List B (second):** fashion, party and occasion-wear creators of any background who fit a cool, young, sexy brand. Middle Eastern is a plus.
- **Quality:** fashion, beauty, lifestyle, party or event content; polished; regular posting; real engagement for their size.
- **Fields per creator:** handle and link, platform, city or country, followers, average views, engagement rate, Iranian yes/no, one line on fit, link to one strong recent post.

## Phase 1: data model and import (backend)

1. New table `shortlist_creators`:
   - **From the CSV:** handle, name, list (A or B), tier, platform, city, country, iranian_note, category, fit_line, source_files.
   - **Measured:** followers, avg_views, engagement_rate, reels_per_week, best_reel_id, best_reel_url, farsi_detected, based_in_iran, fit_score, last_refreshed.
   - **Team fields:** status (new, shortlisted, contacted, agreed, rejected) and notes.
2. Import script and API endpoint `POST /api/shortlist/import` (CSV upload):
   - Merge by handle (lower-case, no `@`).
   - Where two files disagree, keep the newer value.
   - Never overwrite the measured or team fields.
   - Flag rows with a bad handle (for example the literal `verify`) as "Needs handle".
3. Load both current files once on setup.

## Phase 2: enrichment from Instagram (Apify)

New job **"Refresh creators"**, which also appears on the Setup page:

1. Fetch the profile in batches of 20 with `instagram-profile-scraper`. This gives followers, bio, business address and whether the account is private.
2. Fetch the latest 12 reels per creator with `instagram-reel-scraper`, in batches of 5. Save them as reels with `source = "shortlist"` so they can play in the dashboard.
3. Work out:
   - **avg_views:** median views of the reels from the last 60 days.
   - **engagement_rate:** median of (likes + comments) / followers, over the same reels.
   - **reels_per_week:** reels in the last 30 days, divided by 4.3.
   - **best recent post:** the most-viewed reel from the last 60 days.
   - **location:** the city or country from the CSV, upgraded with the business address or bio text when Instagram shows one.
4. **Iranian check:**
   - Persian script in the bio or captions sets `farsi_detected`.
   - Combined with the CSV note, the result is **Yes**, **Likely** or **No**.
5. **Based-in-Iran check:**
   - Tehran, Mashhad, Shiraz, Isfahan, Karaj, a `+98` / `09xx` phone number, or "ایران" as the location sets `based_in_iran`.
   - Those creators are hidden from the lists and shown under a "Hidden: based in Iran" note for review.
6. **Fit score (0–100):**
   - Engagement for their size: 35.
   - Posting regularity: 20.
   - Views beyond followers: 20.
   - Category match (fashion, party, event, beauty): 15.
   - Middle Eastern bonus: 10, List B only.
7. **Quality flags** shown on the row:
   - "Low engagement" when the engagement rate is under 1% for accounts under 500K followers.
   - "Posts rarely" when it's under 1 reel a week.
   - "Private account".
8. Cost: about 42 profiles plus around 500 reels on Apify, roughly $1.50–2.

## Phase 3: dashboard page "Shortlist" (frontend)

1. New nav item **Shortlist**, between Creators and Competitors.
2. Two tabs: **List A: Iranian abroad** (default) and **List B: Other creators**.
3. **List A** is grouped by country in the boss's order (US → Canada → UK → Europe → UAE → Turkey) and sorted by fit score inside each group. **List B** is sorted by fit score, with Middle Eastern creators marked.
4. **Table columns:**
   - Creator, with photo, handle and an ↗ Instagram link.
   - Platform.
   - City and country.
   - Followers.
   - Average views.
   - Engagement rate.
   - Iranian (Yes / Likely / No).
   - Fit line.
   - Best post: a thumbnail that plays in the in-app player.
   - Fit score.
   - Status.
5. **Filters:**
   - country
   - status
   - "Hide flagged"
   - search by handle
6. **Row click** opens a side panel with:
   - the bio
   - the last 12 reels (playable)
   - the quality flags
   - the bot's original notes
   - a notes box for the team
7. **Buttons:**
   - **Refresh creators**: the Phase 2 job.
   - **Upload creator list**: a CSV from the bot, merged by handle.
   - **Add creator**: one handle.
   - **Download for boss**: a CSV with exactly the boss's fields, List A first in country order, then List B.

## Phase 4: connect to the rest of the dashboard

1. **This week:** a small "Creators to contact" box showing the top 3 from List A with status "new".
2. **Brief:** the AI brief can pick UGC creators from the shortlist, starting with List A.
3. The existing **Creators** page (UGC found through hashtags) stays as a separate source. Each row gets an **"Add to shortlist"** button, so good finds can move across.

## Phase 5: check it works

1. Import the two files and confirm 42 creators, the duplicates merged and 1 flagged as "Needs handle".
2. Run Refresh creators and spot-check 5 creators against Instagram for followers, views and the best post.
3. Confirm nobody based in Iran shows in List A or List B.
4. Open the exported CSV and check its columns and order against the boss's list.
5. Take screenshots of both tabs and of a phone-width view.

## Files touched

- `backend/app/models.py`: new `ShortlistCreator` model.
- `backend/app/services/shortlist.py`: new; import, enrichment and scoring.
- `backend/app/services/jobs.py`: add the `shortlist` job.
- `backend/app/main.py`: `/api/shortlist` endpoints (list, import, patch, add, export).
- `frontend/src/pages/Shortlist.tsx`: new page.
- `frontend/src/main.tsx`: nav item and route.
- `frontend/src/pages/Overview.tsx`, `Creators.tsx`: Phase 4 links.

## Open points for you

- Should "Europe" also cover Germany, France, the Netherlands and Sweden? (Assumed yes.)
- Should the shortlist reels also count towards US trends and music? (Assumed no: kept separate, like Iran.)
