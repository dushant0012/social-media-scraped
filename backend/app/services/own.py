"""Sync OUR content: organic reels (Graph API) + ad creatives (Marketing API)."""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from app.clients.meta import MetaClient, MetaError
from app.db import session_scope
from app.models import OwnAd, Reel, Setting
from app.services.common import hashtags_of, parse_dt, save_thumb, save_thumbs, tier_by_percentile, to_int, within_window


def sync_own_reels(log) -> str:
    meta = MetaClient()
    ig = meta.find_ig_account()
    if not ig:
        raise MetaError("No Instagram Business account linked to this token. Open Settings → Check Meta token.")
    log(f"Instagram account @{ig.get('username')} found. Fetching posts...")
    media = [m for m in meta.own_media(ig["id"]) if m.get("media_product_type") == "REELS" or m.get("media_type") == "VIDEO"]
    log(f"{len(media)} reels found. Fetching insights...")
    with ThreadPoolExecutor(6) as ex:
        insights = list(ex.map(lambda m: meta.reel_insights(m["id"]), media))

    with session_scope() as s:
        s.merge(Setting(key="own_account", value={"id": ig["id"], "username": ig.get("username"),
                                                  "followers": ig.get("followers_count")}))
        rows = []
        for m, ins in zip(media, insights):
            r = s.get(Reel, m["id"])
            if not r and not within_window(parse_dt(m.get("timestamp"))):
                continue  # new posts older than 15 days are skipped; reels already stored keep updating
            r = r or Reel(id=m["id"], source="own")
            cap = m.get("caption") or ""
            r.owner = ig.get("username") or "thedressoutlet"
            r.url, r.caption, r.hashtags = m.get("permalink") or "", cap, hashtags_of(cap)
            r.posted_at = parse_dt(m.get("timestamp"))
            r.remote_thumb = m.get("thumbnail_url") or r.remote_thumb
            r.video_url = m.get("media_url")
            r.likes = to_int(ins.get("likes", m.get("like_count")))
            r.comments = to_int(ins.get("comments", m.get("comments_count")))
            r.views, r.reach = to_int(ins.get("views")), to_int(ins.get("reach"))
            r.shares, r.saves = to_int(ins.get("shares")), to_int(ins.get("saved"))
            avg = ins.get("ig_reels_avg_watch_time")
            r.avg_watch_s = round(avg / 1000, 2) if avg else None  # API returns ms
            reach = r.reach or r.views or 1
            # performance = engagement quality (saves & shares weigh most) x scale (log reach),
            # so a 500-view reel with a few saves can't outrank a 30K-view one
            rate = (r.likes + 2 * r.comments + 4 * r.shares + 4 * r.saves) / reach * 100
            r.score = round(rate * math.log10(reach + 10), 2)
            from app.services.dress import apply as dress_apply
            dress_apply(r)
            s.add(r)
            rows.append(r)
        save_thumbs(rows)
        tier_by_percentile(rows, key=lambda x: x.score)
    return f"Synced {len(rows)} of our reels from @{ig.get('username')}."


def _action(actions: list | None, *types: str) -> float:
    for a in actions or []:
        if a.get("action_type") in types:
            return float(a.get("value") or 0)
    return 0.0


def sync_own_ads(log) -> str:
    meta = MetaClient()
    log("Fetching ads from the ad account...")
    ads = meta.own_ads()
    log(f"{len(ads)} ads found. Fetching last-90-day insights...")
    ins = {i["ad_id"]: i for i in meta.ad_insights()}
    purchase = ("purchase", "offsite_conversion.fb_pixel_purchase", "omni_purchase")
    with session_scope() as s:
        rows = []
        for a in ads:
            i = ins.get(a["id"])
            if not i:
                continue  # no delivery in window
            c = a.get("creative") or {}
            o = s.get(OwnAd, a["id"]) or OwnAd(ad_id=a["id"])
            o.name, o.status = a.get("name", ""), a.get("effective_status", "")
            o.created_time = parse_dt(a.get("created_time"))
            o.body = c.get("body") or c.get("title") or ""
            o.ig_media_id = c.get("effective_instagram_media_id")
            o.permalink = c.get("instagram_permalink_url")
            o.is_video = bool(c.get("video_id")) or c.get("object_type") == "VIDEO"
            if not o.thumbnail:
                o.thumbnail = save_thumb(c.get("thumbnail_url") or c.get("image_url"))
            o.spend = float(i.get("spend") or 0)
            o.impressions, o.clicks = to_int(i.get("impressions")), to_int(i.get("clicks"))
            o.ctr = round(float(i.get("ctr") or 0), 2)
            o.video_3s = int(_action(i.get("actions"), "video_view"))
            o.thruplays = int(_action(i.get("video_thruplay_watched_actions"), "video_view"))
            o.p25 = int(_action(i.get("video_p25_watched_actions"), "video_view"))
            o.p50 = int(_action(i.get("video_p50_watched_actions"), "video_view"))
            o.p75 = int(_action(i.get("video_p75_watched_actions"), "video_view"))
            o.p100 = int(_action(i.get("video_p100_watched_actions"), "video_view"))
            o.purchases = _action(i.get("actions"), *purchase)
            o.revenue = _action(i.get("action_values"), *purchase)
            o.roas = round(_action(i.get("purchase_roas"), *purchase) or (o.revenue / o.spend if o.spend else 0), 2)
            o.hook_rate = round(o.video_3s / o.impressions * 100, 1) if o.impressions else 0
            o.hold_rate = round(o.thruplays / o.video_3s * 100, 1) if o.video_3s else 0
            s.add(o)
            rows.append(o)
        # rank only ads with meaningful spend
        eligible = [r for r in rows if r.spend >= 50]
        for r in rows:
            r.tier = None
        tier_by_percentile(eligible, key=lambda x: (x.roas, x.hook_rate))
    return f"Synced {len(rows)} ads with delivery in the last 90 days."


def own_reels(s) -> list[Reel]:
    return list(s.scalars(select(Reel).where(Reel.source == "own").order_by(Reel.posted_at.desc())))
