"""Shared helpers: field extraction, thumbnails, niche filter, scoring math."""
from __future__ import annotations

import hashlib
import math
import re
import statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

import httpx

from app.config import THUMBS_DIR

NICHE_WORDS = [
    "dress", "gown", "prom", "hoco", "homecoming", "formal", "wedding guest", "bridesmaid", "bridal",
    "quince", "quinceañera", "mother of the bride", "cocktail", "evening", "maxi", "midi", "mini dress",
    "satin", "corset", "sequin", "tulle", "gala", "party dress", "outfit", "try on", "tryon", "grwm",
    "haul", "ootd", "fashion", "style", "boutique",
]
_NICHE_RE = re.compile("|".join(re.escape(w) for w in NICHE_WORDS), re.I)


def pick(d: Any, *paths: str, default: Any = None) -> Any:
    """First non-empty value among dotted paths (supports list indexes)."""
    for path in paths:
        cur = d
        for part in path.split("."):
            if isinstance(cur, list):
                cur = cur[int(part)] if part.isdigit() and int(part) < len(cur) else None
            elif isinstance(cur, dict):
                cur = cur.get(part)
            else:
                cur = None
            if cur is None:
                break
        if cur not in (None, "", []):
            return cur
    return default


def to_int(v: Any) -> int:
    try:
        return int(float(v or 0))
    except (TypeError, ValueError):
        return 0


def parse_dt(v: Any) -> datetime | None:
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v, UTC)
    try:
        dt = datetime.fromisoformat(str(v).replace("Z", "+00:00").replace("+0000", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


def hashtags_of(caption: str) -> list[str]:
    return sorted({t.lower() for t in re.findall(r"#(\w+)", caption or "")})


def is_niche(caption: str, tags: list[str]) -> bool:
    return bool(_NICHE_RE.search((caption or "") + " " + " ".join(tags or [])))


def within_window(posted_at: datetime | None, days: int | None = None) -> bool:
    """Only posts from the last `content_days` days are pulled (undated posts are kept)."""
    if posted_at is None:
        return True
    if days is None:
        from app.config import get_settings
        days = get_settings().content_days
    p = posted_at if posted_at.tzinfo else posted_at.replace(tzinfo=UTC)
    return (datetime.now(UTC) - p).days < days


def median(values: list[float]) -> float:
    vals = [v for v in values if v]
    return statistics.median(vals) if vals else 0


def viral_score(views: int, likes: int, comments: int, posted_at: datetime | None) -> float:
    eng = views + likes * 3 + comments * 8
    if not posted_at:
        return float(eng)
    age_h = max((datetime.now(UTC) - posted_at).total_seconds() / 3600, 0)
    return round(eng * math.exp(-age_h / (7 * 24)), 2)


def tier_by_percentile(items: list, key) -> None:
    """Set .tier = top/bottom for top & bottom 20% (needs >=5 items)."""
    ranked = sorted(items, key=key, reverse=True)
    n = len(ranked)
    cut = max(1, n // 5) if n >= 5 else 0
    for i, it in enumerate(ranked):
        it.tier = "top" if i < cut else "bottom" if cut and i >= n - cut else None


def save_thumb(remote: str | None) -> str | None:
    """Thumbnail URL served through our /api/img proxy (IG CDN blocks hotlinking). Nothing is saved to disk."""
    if not remote:
        return None
    from urllib.parse import quote
    return f"/api/img?u={quote(remote, safe='')}"


def fetch_image(remote: str) -> bytes | None:
    try:
        r = httpx.get(remote, timeout=20, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
    except httpx.HTTPError:
        return None
    return r.content if r.status_code == 200 and r.content else None


def save_thumbs(objs: list, attr_remote: str = "remote_thumb") -> None:
    for o in objs:  # always refresh: CDN links expire, so point at the newest one
        if getattr(o, attr_remote, None):
            o.thumbnail = save_thumb(getattr(o, attr_remote))
