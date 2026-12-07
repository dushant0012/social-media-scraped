"""Competitor intelligence: profile snapshots over time and per-brand performance numbers."""
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from statistics import median

from sqlalchemy import select

from app.clients import apify
from app.db import session_scope
from app.models import Competitor, CompetitorSnapshot, Reel
from app.services.common import save_thumb, to_int

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def snapshot(log) -> str:
    """Read each tracked brand's Instagram profile and store today's followers and post count."""
    with session_scope() as s:
        comps = {c.ig_handle: c.id for c in s.scalars(select(Competitor).where(Competitor.active.is_(True), Competitor.ig_handle.is_not(None)))}
    handles = list(comps)
    found = 0
    for i in range(0, len(handles), 20):
        batch = handles[i:i + 20]
        log(f"Reading profiles {i + 1}-{i + len(batch)} of {len(handles)}...")
        try:
            items = apify.profiles(batch)
        except apify.ApifyError as e:
            log(f"Skipped a batch: {str(e)[:120]}")
            continue
        today = datetime.now(UTC).date()
        with session_scope() as s:
            for p in items:
                h = (p.get("username") or "").lower()
                if h not in comps:
                    continue
                c = s.get(Competitor, comps[h])
                c.followers = to_int(p.get("followersCount")) or c.followers
                c.posts_count = to_int(p.get("postsCount")) or c.posts_count
                c.bio = p.get("biography") or c.bio or ""
                c.profile_pic = save_thumb(p.get("profilePicUrlHD") or p.get("profilePicUrl")) or c.profile_pic
                # one reading per brand per day; a re-run the same day replaces it
                old = s.scalar(select(CompetitorSnapshot).where(
                    CompetitorSnapshot.competitor_id == c.id, CompetitorSnapshot.platform == "instagram",
                    CompetitorSnapshot.day == today))
                snap = old or CompetitorSnapshot(competitor_id=c.id, platform="instagram", day=today)
                snap.followers, snap.posts = c.followers, c.posts_count
                s.add(snap)
                found += 1
    return f"Saved profile snapshots for {found} of {len(handles)} brands."


def _growth(history: list[CompetitorSnapshot], days: int) -> int | None:
    """Follower change over the last `days`, from the closest reading at or before that date."""
    if len(history) < 2:
        return None
    latest = history[-1]
    cutoff = latest.day - timedelta(days=days)
    past = [h for h in history if h.day <= cutoff] or history[:1]
    base = past[-1]
    if base is latest or latest.followers is None or base.followers is None:
        return None
    return latest.followers - base.followers


def stats(s, c: Competitor, platform: str = "instagram") -> dict:
    """Engagement rate, posting rhythm, best weekday and format, growth."""
    reels = list(s.scalars(select(Reel).where(Reel.competitor_id == c.id, Reel.platform == platform)))
    now = datetime.now(UTC)
    def age(r):
        p = r.posted_at
        return (now - (p if p.tzinfo else p.replace(tzinfo=UTC))).days if p else 9999
    recent = [r for r in reels if age(r) <= 60]
    last30 = [r for r in reels if age(r) <= 30]

    er = None
    fol = c.tt_followers if platform == "tiktok" else c.followers
    if fol and recent:
        raw = median([(r.likes + r.comments) / fol * 100 for r in recent])
        er = round(raw, 3 if raw < 0.1 else 2)  # big accounts sit near 0.02%; keep it visible

    by_day, by_fmt = defaultdict(list), defaultdict(list)
    for r in recent:
        if r.posted_at:
            by_day[r.posted_at.weekday()].append(r.views)
        if (f := (r.analysis or {}).get("format")):
            by_fmt[f].append(r.views)
    best_day = WEEKDAYS[max(by_day, key=lambda d: median(by_day[d]))] if len(by_day) >= 2 else None
    best_fmt = max(by_fmt, key=lambda f: median(by_fmt[f])) if by_fmt else None

    history = list(s.scalars(select(CompetitorSnapshot).where(
        CompetitorSnapshot.competitor_id == c.id, CompetitorSnapshot.platform == platform).order_by(CompetitorSnapshot.day)))
    views = sorted(r.views for r in reels)
    return {
        "reel_count": len(reels),
        "median_views": views[len(views) // 2] if views else 0,
        "best_outlier": max((r.outlier for r in reels), default=0),
        "engagement_rate": er,
        "posts_per_week": round(len(last30) / 4.3, 1) if reels else None,
        "best_day": best_day,
        "best_format": best_fmt,
        "growth_7d": _growth(history, 7),
        "growth_30d": _growth(history, 30),
        "history": [{"day": h.day.isoformat(), "followers": h.followers, "posts": h.posts} for h in history],
    }
