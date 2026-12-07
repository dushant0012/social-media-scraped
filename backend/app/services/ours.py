"""Our other accounts (not linked to the Meta token): latest public reels and posts, shown in Our content.

Stored as source="ours" so they sit next to the Meta-synced reels of the linked account (source="own")
without changing that account's numbers, tiers or the brief. Public numbers only: views, likes, comments.
"""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select

from app.clients import apify
from app.clients import scrapecreators as sc
from app.db import session_scope
from app.models import Reel, Setting
from app.services.common import save_thumbs, tier_by_percentile

# platform, handle, label. thedressoutletla (US) comes from Meta with full insights.
OUR_ACCOUNTS = [
    {"platform": "instagram", "handle": "thedressoutletla", "label": "The Dress Outlet US", "via": "meta"},
    {"platform": "instagram", "handle": "kos.couture", "label": "KOS Couture"},
    {"platform": "instagram", "handle": "thedressoutletuk", "label": "The Dress Outlet UK"},
    {"platform": "instagram", "handle": "wholesaledressoutlet", "label": "Wholesale Dress Outlet"},
    {"platform": "tiktok", "handle": "shoptdo", "label": "The Dress Outlet US (TikTok)"},
    {"platform": "tiktok", "handle": "koscouture", "label": "KOS Couture (TikTok)"},
    {"platform": "tiktok", "handle": "thedressoutletuk", "label": "The Dress Outlet UK (TikTok)"},
    {"platform": "pinterest", "handle": "thedressoutlet", "label": "The Dress Outlet (Pinterest)"},
    {"platform": "pinterest", "handle": "thedresswarehouse", "label": "DressOutlet.com (Pinterest)"},
]


def accounts(s) -> list[dict]:
    st = s.get(Setting, "our_accounts")
    if not st:
        st = Setting(key="our_accounts", value=OUR_ACCOUNTS)
        s.add(st)
        s.flush()
    have = {(a["platform"], a["handle"]) for a in st.value}
    missing = [a for a in OUR_ACCOUNTS if (a["platform"], a["handle"]) not in have]
    if missing:  # new default accounts get added to a saved list
        st.value = list(st.value) + missing
        s.flush()
    return list(st.value)


def _fetch_instagram(handle: str, log) -> list[dict]:
    """ScrapeCreators first (1 credit per account); Apify reel scraper as a fallback."""
    try:
        items = sc.ig_reels(handle)
        if not items:  # an account without reels: take its latest posts instead
            items = sc.ig_posts(handle)
        return items
    except sc.ScrapeCreatorsError as e:
        log(f"ScrapeCreators failed for @{handle} ({str(e)[:80]}), trying Apify...")
        return apify.profile_reels([handle], 12)


def sync(log) -> str:
    from app.services.trends import _upsert_reel
    with session_scope() as s:
        accs = [a for a in accounts(s) if a["platform"] == "instagram" and a.get("via") != "meta" and a.get("active", True)]
    out = []
    for a in accs:
        h = a["handle"].lower()
        log(f"Pulling latest posts from @{h}...")
        try:
            items = _fetch_instagram(h, log)
        except Exception as e:
            out.append(f"@{h}: failed ({str(e)[:60]})")
            continue
        with session_scope() as s:
            rows = [r for it in items if (it.get("ownerUsername") or h).lower() == h
                    and (r := _upsert_reel(s, {**it, "ownerUsername": h}, "ours"))]
            save_thumbs(rows)
            out.append(f"@{h}: {len(rows)}")
    with session_scope() as s:  # top / bottom per account, by engagement per view
        by = defaultdict(list)
        for r in s.scalars(select(Reel).where(Reel.source == "ours")):
            by[r.owner].append(r)
        for rs in by.values():
            tier_by_percentile(rs, key=lambda r: (r.likes + 2 * r.comments) / max(r.views, 1) * 100 if r.views else r.likes)
    return "Our accounts (last 15 days): " + ", ".join(out)
