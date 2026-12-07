"""TikTok: competitor videos and dress-hashtag trends, stored as reels with platform="tiktok"."""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import select

from app.clients import apify
from app.db import session_scope
from app.models import Competitor, CompetitorSnapshot, Reel, Setting
from app.services import dress
from app.services.common import hashtags_of, is_niche, median, parse_dt, save_thumbs, to_int, viral_score, within_window

PER_BRAND = 10
PER_TAG = 15
TAGS = 8  # first N dress hashtags from Settings


def _upsert(s, it: dict, source: str, competitor_id: int | None = None, hashtag: str | None = None) -> Reel | None:
    vid = str(it.get("id") or "")
    if not vid:
        return None
    if not within_window(parse_dt(it.get("createTimeISO"))):
        return None  # only the last 15 days
    rid = f"tt_{vid}"
    r = s.get(Reel, rid) or Reel(id=rid, source=source, platform="tiktok")
    if r.source == "hashtag" and source == "competitor":
        r.source = "competitor"
    author, music, meta = it.get("authorMeta") or {}, it.get("musicMeta") or {}, it.get("videoMeta") or {}
    cap = it.get("text") or ""
    r.platform = "tiktok"
    r.competitor_id = competitor_id or r.competitor_id
    r.hashtag = hashtag or r.hashtag
    r.owner = (author.get("name") or "").lower()
    r.url = it.get("webVideoUrl") or f"https://www.tiktok.com/@{r.owner}/video/{vid}"
    r.caption = cap
    r.hashtags = [h["name"].lower() for h in it.get("hashtags") or [] if h.get("name")] or hashtags_of(cap)
    r.posted_at = parse_dt(it.get("createTimeISO"))
    r.duration_s = meta.get("duration")
    r.views = to_int(it.get("playCount"))
    r.likes = to_int(it.get("diggCount"))
    r.comments = to_int(it.get("commentCount"))
    r.shares = to_int(it.get("shareCount"))
    r.saves = to_int(it.get("collectCount"))
    r.video_url = next(iter(it.get("mediaUrls") or []), None) or r.video_url
    r.remote_thumb = meta.get("coverUrl") or meta.get("originalCoverUrl") or r.remote_thumb
    r.media_type = "video"
    r.audio_id = f"tt_{music['musicId']}" if music.get("musicId") else None
    r.audio_title = music.get("musicName")
    r.audio_artist = music.get("musicAuthor")
    r.audio_original = bool(music.get("musicOriginal"))
    r.paid_partnership = bool(it.get("isAd") or it.get("isSponsored"))
    r.is_niche = False if source in ("ours", "iran", "arab") else source == "competitor" or is_niche(cap, r.hashtags)
    dress.apply(r)
    if r.dress_ok is False:
        r.is_niche = False
    r.score = viral_score(r.views, r.likes, r.comments, r.posted_at)
    s.add(r)
    return r


def _outliers(s) -> None:
    by = defaultdict(list)
    for r in s.scalars(select(Reel).where(Reel.platform == "tiktok")):
        by[r.owner].append(r)
    for reels in by.values():
        v = [r.views for r in reels if r.views > 0]
        med = median(v) if len(v) >= 5 else 0
        for r in reels:
            r.outlier = round(r.views / med, 2) if med else 0


def sync_competitors(log) -> str:
    """Last videos of each retail and wholesale brand. Without a known TikTok handle the Instagram one is tried;
    if TikTok has that account it becomes the brand's TikTok handle."""
    with session_scope() as s:
        comps = list(s.scalars(select(Competitor).where(
            Competitor.active.is_(True), Competitor.segment.not_in(("iran", "arab")),
            Competitor.tt_handle.is_not(None) | Competitor.ig_handle.is_not(None))))
        hmap = {(c.tt_handle or c.ig_handle).lower(): c.id for c in comps}
    handles, total, found = list(hmap), 0, set()
    today = datetime.now(UTC).date()
    for i in range(0, len(handles), 10):
        batch = handles[i:i + 10]
        log(f"TikTok videos {i + 1}-{i + len(batch)} of {len(handles)} brands...")
        try:
            items = apify.tiktok_profiles(batch, PER_BRAND)
        except apify.ApifyError as e:
            log(f"Skipped a batch: {str(e)[:120]}")
            continue
        with session_scope() as s:
            rows = []
            for it in items:
                a = it.get("authorMeta") or {}
                h = (a.get("name") or "").lower()
                if h not in hmap:
                    continue
                c = s.get(Competitor, hmap[h])
                if h not in found:
                    found.add(h)
                    c.tt_handle, c.tt_synced = h, datetime.now(UTC)
                    if (fans := to_int(a.get("fans"))):
                        c.tt_followers = fans
                        snap = s.scalar(select(CompetitorSnapshot).where(
                            CompetitorSnapshot.competitor_id == c.id, CompetitorSnapshot.platform == "tiktok",
                            CompetitorSnapshot.day == today)) or CompetitorSnapshot(competitor_id=c.id, platform="tiktok", day=today)
                        snap.followers, snap.posts = fans, to_int(a.get("video")) or None
                        s.add(snap)
                if (r := _upsert(s, it, "competitor", c.id)):
                    rows.append(r)
            save_thumbs(rows)
            total += len(rows)
    with session_scope() as s:
        _outliers(s)
    return f"Saved {total} TikTok videos from {len(found)} of {len(handles)} brands."


def sync_trends(log) -> str:
    with session_scope() as s:
        tags = list((s.get(Setting, "hashtags") or Setting(value=[])).value)[:TAGS]
    if not tags:
        return "No hashtags configured."
    log(f"TikTok hashtags {', '.join('#' + t for t in tags)}...")
    items = apify.tiktok_hashtags(tags, PER_TAG)
    with session_scope() as s:
        rows = []
        for it in items:
            hs = [h.get("name", "").lower() for h in it.get("hashtags") or []]
            if (r := _upsert(s, it, "hashtag", hashtag=next((t for t in tags if t in hs), tags[0]))):
                rows.append(r)
        save_thumbs(rows)
        n = len(rows)
    with session_scope() as s:
        _outliers(s)
    return f"Saved {n} TikTok videos from {len(tags)} hashtags."


def fresh_video_url(url: str) -> str | None:
    """Apify's stored copy expires with its storage; scrape the single video again for a new one."""
    items = apify.tiktok_video(url)
    return next((u for i in items for u in (i.get("mediaUrls") or [])), None)
