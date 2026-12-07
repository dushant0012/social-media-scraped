"""Scrape competitor + hashtag reels, score breakouts, build trending-audio and UGC lists."""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import select

from app.clients import apify
from app.config import get_settings
from app.db import session_scope
from app.models import Competitor, Creator, Reel, Setting
from app.services import dress
from app.services.common import (hashtags_of, is_niche, median, parse_dt, pick, save_thumbs, to_int,
                                 viral_score, within_window)


def _upsert_reel(s, item: dict, source: str, competitor_id: int | None = None, hashtag: str | None = None) -> Reel | None:
    rid = str(pick(item, "id", "shortCode", "shortcode") or "")
    if not rid:
        return None
    if not within_window(parse_dt(pick(item, "timestamp", "takenAt", "taken_at"))):
        return None  # only the last 15 days (content_days) are pulled
    if (existing := s.get(Reel, rid)) and existing.source in ("own", "ours") and source != existing.source:
        return None  # never overwrite our own reel
    r = s.get(Reel, rid) or Reel(id=rid, source=source)
    if r.source == "shortlist" and source != "shortlist":
        return None  # keep shortlist creators' reels in their own section
    if r.source == "hashtag" and source == "competitor":
        r.source = "competitor"  # competitor attribution wins
    cap = pick(item, "caption", default="") or ""
    music = pick(item, "musicInfo", "music_info", "clipsMusicAttributionInfo", default={}) or {}
    short = pick(item, "shortCode", "shortcode")
    r.competitor_id = competitor_id or r.competitor_id
    r.hashtag = hashtag or r.hashtag
    r.owner = (pick(item, "ownerUsername", "owner.username", "username", default="") or "").lower()
    r.url = pick(item, "url", default=f"https://www.instagram.com/reel/{short}/" if short else "")
    r.caption = cap
    r.hashtags = [h.lower() for h in (pick(item, "hashtags") or hashtags_of(cap))]
    r.posted_at = parse_dt(pick(item, "timestamp", "takenAt", "taken_at"))
    r.duration_s = pick(item, "videoDuration", "video_duration")
    r.views = to_int(pick(item, "videoPlayCount", "videoViewCount", "playCount", "video_play_count"))
    r.likes = max(to_int(pick(item, "likesCount", "likes", "like_count")), 0)
    r.comments = to_int(pick(item, "commentsCount", "comments_count"))
    r.remote_thumb = pick(item, "displayUrl", "thumbnailUrl", "display_url") or r.remote_thumb
    r.video_url = pick(item, "videoUrl", "video_url")
    kind = str(pick(item, "type", "productType", default="")).lower()
    r.media_type = "video" if r.video_url else "carousel" if kind in ("sidecar", "carousel") else "image"
    if not r.video_url:
        imgs = pick(item, "images", default=[]) or [c.get("displayUrl") for c in pick(item, "childPosts", default=[]) or []]
        r.images = [u for u in imgs if u][:10] or ([r.remote_thumb] if r.remote_thumb else [])
    r.audio_id = str(pick(music, "audio_id", "audioId", "audio_cluster_id", default="") or "") or None
    r.audio_title = pick(music, "song_name", "songName", "title")
    r.audio_artist = pick(music, "artist_name", "artistName", "artist")
    r.audio_original = bool(pick(music, "uses_original_audio", "usesOriginalAudio", default=False))
    r.paid_partnership = bool(pick(item, "isPaidPartnership", "paidPartnership", "is_paid_partnership", default=False))
    # Iran reels get their own tab and stay out of the US analysis (breakouts, music, brief)
    r.is_niche = False if r.source in ("iran", "arab", "shortlist", "ours") else source == "competitor" or is_niche(cap, r.hashtags)
    dress.apply(r)
    if r.dress_ok is False:
        r.is_niche = False  # not a dress: hidden everywhere
    r.score = viral_score(r.views, r.likes, r.comments, r.posted_at)
    s.add(r)
    return r


def profile_reels(handles: list[str], per_profile: int, log=None) -> list[dict]:
    """Latest reels of several profiles: ScrapeCreators (1 credit per profile) when its key is set, else Apify."""
    from app.clients import scrapecreators as sc
    if not get_settings().scrapecreators_api_key:
        return apify.profile_reels(handles, per_profile)
    out = []
    for h in handles:
        try:
            out += [{**it, "ownerUsername": it.get("ownerUsername") or h} for it in sc.ig_reels(h)[:per_profile]]
        except sc.ScrapeCreatorsError as e:
            if log:
                log(f"@{h}: {str(e)[:100]}")
    return out


def _recompute_outliers(s) -> None:
    """outlier = views / that account's median views (needs >=3 reels from the account)."""
    by_owner: dict[str, list[Reel]] = defaultdict(list)
    for r in s.scalars(select(Reel).where(Reel.source != "own", Reel.platform == "instagram")):
        by_owner[r.owner].append(r)
    for reels in by_owner.values():
        vids = [r.views for r in reels if r.views > 0]
        # need enough of the account's own reels for "usual views" to mean something
        med = median(vids) if len(vids) >= 5 else 0
        for r in reels:
            r.outlier = round(r.views / med, 2) if med else 0


def sync_competitors(log, segment: str | None = None) -> str:
    cfg = get_settings()
    with session_scope() as s:
        q = select(Competitor).where(Competitor.active, Competitor.ig_handle.is_not(None))
        q = q.where(Competitor.segment == segment) if segment else q.where(Competitor.segment.not_in(("iran", "arab")))
        comps = list(s.scalars(q))
        handle_map = {c.ig_handle.lower(): c.id for c in comps if c.ig_handle}
    if not handle_map:
        return "No competitors with Instagram handles yet. Add handles in the Competitors page."
    total = 0
    handles = list(handle_map)
    for i in range(0, len(handles), 10):  # batches keep each Apify run under the sync timeout
        batch = handles[i:i + 10]
        log(f"Scraping reels from {', '.join('@' + h for h in batch)}...")
        items = profile_reels(batch, cfg.reels_per_competitor, log)
        with session_scope() as s:
            rows = []
            for it in items:
                owner = (pick(it, "ownerUsername", "owner.username", default="") or "").lower()
                r = _upsert_reel(s, it, "competitor", handle_map.get(owner))
                if r:
                    rows.append(r)
            for h in batch:
                c = s.get(Competitor, handle_map[h])
                c.last_synced = datetime.now(UTC)
            s.commit()  # release the write lock before progress() writes from its own session
            log(f"Saving thumbnails for {len(rows)} reels...")
            save_thumbs(rows)
            total += len(rows)
    with session_scope() as s:
        _recompute_outliers(s)
    return f"Scraped {total} competitor reels from {len(handles)} accounts."


US_QUERIES = ["prom dress", "homecoming dress", "wedding guest dress", "evening gown", "formal dress",
              "bridesmaid dress", "mother of the bride dress", "quinceanera dress", "cocktail dress", "dress try on haul"]


def search_trends(log, queries: list[str], source: str, windows=("last-week", "last-month")) -> int:
    """Recent dress reels by keyword through ScrapeCreators (1 credit per query and window).
    Only reels from the last 15 days that pass the dress filter are kept."""
    from app.clients import scrapecreators as sc
    total = 0
    for q in queries:
        items, seen = [], set()
        for w in windows:
            try:
                for it in sc.ig_search_reels(q, w):
                    if it["id"] and it["id"] not in seen:
                        seen.add(it["id"])
                        items.append(it)
            except sc.ScrapeCreatorsError as e:
                log(f"'{q}' ({w}): {str(e)[:100]}")
        with session_scope() as s:
            rows = []
            for it in items:
                if source in REGIONS and (not _is_video(it) or not _region_ok(it)):
                    continue
                if (r := _upsert_reel(s, it, source, hashtag=q.replace(" ", "_"))):
                    rows.append(r)
            save_thumbs(rows)
            total += len(rows)
        log(f"'{q}': kept {len(rows)} of {len(items)}")
    return total


def sync_hashtags(log, per_tag: int | None = None, max_tags: int | None = None) -> str:
    if get_settings().scrapecreators_api_key:  # recent reels by keyword; Apify hashtag top posts are mostly old
        n = search_trends(log, US_QUERIES, "hashtag")
        with session_scope() as s:
            _recompute_outliers(s)
        return f"Saved {n} recent dress reels from {len(US_QUERIES)} searches (last 15 days)."
    return sync_hashtags_apify(log, per_tag, max_tags)


def sync_hashtags_apify(log, per_tag: int | None = None, max_tags: int | None = None) -> str:
    cfg = get_settings()
    with session_scope() as s:
        tags = list((s.get(Setting, "hashtags") or Setting(value=[])).value)[:max_tags]
    if not tags:
        return "No hashtags configured."
    total = 0
    for i in range(0, len(tags), 5):
        batch = tags[i:i + 5]
        log(f"Scraping hashtags {', '.join('#' + t for t in batch)}...")
        items = apify.hashtag_reels(batch, per_tag or cfg.reels_per_hashtag)
        with session_scope() as s:
            rows = []
            for it in items:
                tag = next((t for t in batch if t in [h.lower() for h in (pick(it, "hashtags") or [])]), batch[0])
                r = _upsert_reel(s, it, "hashtag", hashtag=tag)
                if r:
                    rows.append(r)
            save_thumbs(rows)
            total += len(rows)
    with session_scope() as s:
        _recompute_outliers(s)
    return f"Scraped {total} hashtag reels from {len(tags)} hashtags."


IRAN_HASHTAGS = ["لباس_مجلسی", "لباس_شب", "مدل_لباس", "لباس_نامزدی", "مزون", "لباس_مجلسی_زنانه", "مانتو"]


# women's dresses only: drop reels about other products unless the caption is clearly about a dress/gown
_NOT_DRESS = re.compile(r"مانتو|کیف|کفش|شلوار|مردانه|آقایان|بچگانه|کودک|حجاب|روسری|شال|چادر|عبا|اکسسوری|ادکلن|عطر|"
                        r"آرایش|میکاپ|(men|menswear|kids|bags?|shoes|perfume|makeup|abaya|hijab|pants|trousers|suit)", re.I)
_DRESS = re.compile(r"لباس|پیراهن|مجلسی|عروس|نامزدی|گان|(dress|dresses|gown|gowns|bridal|couture|prom|evening)", re.I)


def is_dress_reel(caption: str | None) -> bool:
    c = caption or ""
    return not _NOT_DRESS.search(c) or bool(_DRESS.search(c))


def _is_video(it: dict) -> bool:
    return bool(pick(it, "videoUrl", "video_url")) or str(pick(it, "type", default="")).lower() == "video"


ARAB_HASHTAGS = ["فساتين_سهرة", "فستان_سهرة", "فساتين", "فساتين_زفاف", "فستان_خطوبة", "فساتين_سواريه"]
REGIONS = {"iran": ("Iran", IRAN_HASHTAGS), "arab": ("Arab", ARAB_HASHTAGS)}


def _region_ok(it: dict) -> bool:
    cap = pick(it, "caption", default="") or ""
    tags = [h.lower() for h in (pick(it, "hashtags") or hashtags_of(cap))]
    return is_dress_reel(cap) and dress.judge(cap, tags)[0] is not False


def sync_region(log, region: str, per_tag: int | None = None, include_creators: bool = True) -> str:
    """Iran or Arab reels: tracked creators of that segment + its dress hashtags. Videos only, dresses only.
    Shown only in that tab; kept out of the US breakouts, music and brief."""
    cfg = get_settings()
    label, default_tags = REGIONS[region]
    with session_scope() as s:
        tags = list((s.get(Setting, f"{region}_hashtags") or Setting(value=default_tags)).value)
        creators = {c.ig_handle.lower(): c.id for c in s.scalars(select(Competitor).where(
            Competitor.segment == region, Competitor.active, Competitor.ig_handle.is_not(None)))} if include_creators else {}
    total = 0

    def save(items, competitor_map=None, batch_tags=None):
        nonlocal total
        with session_scope() as s:
            rows = []
            for it in items:
                if not _is_video(it) or not _region_ok(it):
                    continue  # reels only, women's dresses only
                owner = (pick(it, "ownerUsername", "owner.username", default="") or "").lower()
                tag = None
                if batch_tags:
                    tag = next((t for t in batch_tags if t in [h.lower() for h in (pick(it, "hashtags") or [])]), batch_tags[0])
                if (r := _upsert_reel(s, it, region, (competitor_map or {}).get(owner), hashtag=tag)):
                    rows.append(r)
            if competitor_map:
                for cid in competitor_map.values():
                    s.get(Competitor, cid).last_synced = datetime.now(UTC)
            save_thumbs(rows)
            total += len(rows)

    handles = list(creators)
    skipped = []
    for i in range(0, len(handles), 5):  # small batches stay under Apify's sync time limit
        batch = handles[i:i + 5]
        log(f"Scraping {label} creators {', '.join('@' + h for h in batch)}...")
        try:
            save(profile_reels(batch, cfg.reels_per_competitor, log), {h: creators[h] for h in batch})
        except apify.ApifyError as e:  # one slow batch shouldn't lose the rest
            skipped += batch
            log(f"Skipped {', '.join(batch)}: {str(e)[:120]}")
    if cfg.scrapecreators_api_key:  # recent reels by keyword (hashtag words), 2 credits per tag
        total += search_trends(log, [t.replace("_", " ") for t in tags if t not in ("مانتو",)], region)
    else:
        for i in range(0, len(tags), 5):
            batch = tags[i:i + 5]
            log(f"Scraping {label} hashtags {', '.join('#' + t for t in batch)}...")
            save(apify.hashtag_reels(batch, per_tag or cfg.reels_per_hashtag), batch_tags=batch)
    with session_scope() as s:
        _recompute_outliers(s)
    note = f" Couldn't reach {', '.join('@' + h for h in skipped)} this time." if skipped else ""
    return f"Scraped {total} {label} reels from {len(handles)} creators and {len(tags)} hashtags.{note}"


def sync_iran(log) -> str:
    return sync_region(log, "iran")


def sync_arab(log) -> str:
    return sync_region(log, "arab")


def trending_audio(s, days: int = 14, limit: int = 30, region: str = "us") -> list[dict]:
    since = datetime.now(UTC) - timedelta(days=days)
    prev = since - timedelta(days=days)
    where = Reel.source == region if region in REGIONS else Reel.is_niche
    rows = s.scalars(select(Reel).where(Reel.audio_id.is_not(None), where, Reel.audio_original.is_(False), dress.visible()))
    agg: dict[str, dict] = {}
    for r in rows:
        if not r.posted_at:
            continue
        posted = r.posted_at if r.posted_at.tzinfo else r.posted_at.replace(tzinfo=UTC)
        a = agg.setdefault(r.audio_id, {"audio_id": r.audio_id, "title": r.audio_title or "Unknown sound",
                                        "artist": r.audio_artist or "", "recent": 0, "previous": 0,
                                        "total_views": 0, "accounts": set(), "examples": []})
        if posted >= since:
            a["recent"] += 1
            a["total_views"] += r.views
            a["accounts"].add(r.owner)
            a["examples"].append({"id": r.id, "url": r.url, "thumbnail": r.thumbnail, "views": r.views, "owner": r.owner})
        elif posted >= prev:
            a["previous"] += 1
    out = []
    for a in agg.values():
        if not a["recent"]:
            continue
        a["growth"] = round((a["recent"] - a["previous"]) / max(a["previous"], 1) * 100)
        a["accounts"] = len(a["accounts"])
        a["examples"] = sorted(a["examples"], key=lambda e: -e["views"])[:4]
        a["trend_score"] = a["recent"] * 10 + a["accounts"] * 5 + a["total_views"] / 100_000
        out.append(a)
    return sorted(out, key=lambda a: -a["trend_score"])[:limit]


# ---------------- UGC ----------------
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def sync_ugc(log, min_f: int = 2_000, max_f: int = 250_000) -> str:
    with session_scope() as s:
        brand = {c.ig_handle.lower() for c in s.scalars(select(Competitor)) if c.ig_handle}
        own = (s.get(Setting, "own_account") or Setting(value={})).value.get("username", "thedressoutlet")
        reels = list(s.scalars(select(Reel).where(Reel.source == "hashtag", Reel.is_niche)))
    by_owner: dict[str, list[Reel]] = defaultdict(list)
    for r in reels:
        if r.owner and r.owner not in brand and r.owner != own:
            by_owner[r.owner].append(r)
    candidates = sorted(by_owner, key=lambda o: -max(x.views for x in by_owner[o]))[:60]
    if not candidates:
        return "No UGC candidates yet. Run the hashtag scrape first."
    log(f"Enriching {len(candidates)} creator profiles...")
    profiles = {}
    for i in range(0, len(candidates), 20):
        for p in apify.profiles(candidates[i:i + 20]):
            profiles[(p.get("username") or "").lower()] = p
    kept = 0
    with session_scope() as s:
        for u in candidates:
            p = profiles.get(u, {})
            followers = to_int(p.get("followersCount"))
            if followers and not (min_f <= followers <= max_f):
                continue
            rs = by_owner[u]
            med_views = median([r.views for r in rs])
            er = median([(r.likes + r.comments) / followers * 100 for r in rs]) if followers else 0
            best_outlier = max((r.views / followers) for r in rs) if followers else 0
            bio = p.get("biography") or ""
            c = s.get(Creator, u) or Creator(username=u)
            c.full_name, c.followers, c.bio = p.get("fullName") or "", followers or None, bio
            c.email = p.get("businessEmail") or (m.group(0) if (m := _EMAIL.search(bio)) else None)
            c.external_url = p.get("externalUrl")
            c.reel_count, c.median_views = len(rs), int(med_views)
            c.engagement_rate = round(er, 2)
            c.sample_reel_id = max(rs, key=lambda r: r.views).id
            # 0-100: engagement (40) + reach beyond followers (30) + volume in niche (20) + contactable (10)
            c.ugc_score = round(min(er, 10) * 4 + min(best_outlier, 3) * 10 + min(len(rs), 4) * 5 + (10 if c.email else 0), 1)
            s.add(c)
            kept += 1
    return f"Scored {kept} UGC creators."


# ---------------- handle resolver ----------------
_IG = re.compile(r"instagram\.com/([A-Za-z0-9_.]{2,30})/?[\"'?]", re.I)
_SKIP = {"p", "reel", "reels", "explore", "accounts", "stories", "share", "tv"}


def resolve_handles(log) -> str:
    with session_scope() as s:
        todo = [(c.id, c.website) for c in s.scalars(select(Competitor).where(Competitor.ig_handle.is_(None)))]
    found = 0
    for cid, site in todo:
        try:
            html = httpx.get(site, timeout=20, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}).text
        except httpx.HTTPError:
            continue
        handle = next((h for h in _IG.findall(html) if h.lower() not in _SKIP), None)
        if handle:
            with session_scope() as s:
                s.get(Competitor, cid).ig_handle = handle.lower().rstrip(".")
            found += 1
            log(f"{site} → @{handle}")
    return f"Found {found} of {len(todo)} missing handles. Please verify them in Competitors."
