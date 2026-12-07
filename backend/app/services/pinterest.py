"""Pinterest pins through ScrapeCreators: our profiles' latest pins plus dress searches (trending).

Stored as reels with platform="pinterest" (source "ours" for our profiles, "hashtag" for searches),
so the dashboard's platform switch shows them. Last 15 days and dresses only, like everything else.
"""
from __future__ import annotations

from email.utils import parsedate_to_datetime

from app.clients import scrapecreators as sc
from app.db import session_scope
from app.models import Reel, Setting
from app.services import dress
from app.services.common import hashtags_of, save_thumbs, to_int, viral_score, within_window

PROFILES = ["thedressoutlet", "thedresswarehouse", "thedressoutletuk"]
QUERIES = ["prom dress 2027", "evening gown", "wedding guest dress", "homecoming dress", "mother of the bride dress",
           "فساتين سهرة"]


def _dt(v):
    try:
        return parsedate_to_datetime(v) if v else None
    except (TypeError, ValueError):
        return None


def _img(p: dict) -> str | None:
    imgs = p.get("images") or {}
    for k in ("orig", "736x", "474x", "236x", "170x"):
        if isinstance(imgs.get(k), dict) and imgs[k].get("url"):
            return imgs[k]["url"]
    return None


def _video(p: dict) -> str | None:
    vl = ((p.get("videos") or {}).get("video_list")) or {}
    for k in ("V_720P", "V_HLSV4", "V_EXP7"):
        if isinstance(vl.get(k), dict) and vl[k].get("url", "").endswith(".mp4"):
            return vl[k]["url"]
    return next((v.get("url") for v in vl.values() if isinstance(v, dict) and str(v.get("url", "")).endswith(".mp4")), None)


def _upsert(s, p: dict, source: str, owner: str | None, query: str | None = None) -> Reel | None:
    pid = str(p.get("id") or "")
    posted = _dt(p.get("created_at"))
    if not pid or not within_window(posted):
        return None
    rid = f"pin_{pid}"
    r = s.get(Reel, rid) or Reel(id=rid, source=source, platform="pinterest")
    pinner = p.get("pinner") or p.get("native_creator") or {}
    text = " ".join(x for x in (p.get("title") or p.get("grid_title"), p.get("description")) if x)
    r.platform = "pinterest"
    r.owner = (owner or pinner.get("username") or "").lower()
    r.url = f"https://www.pinterest.com/pin/{pid}/"
    r.caption = text
    r.hashtags = hashtags_of(text)
    r.hashtag = query or r.hashtag
    r.posted_at = posted
    r.saves = to_int(((p.get("aggregated_pin_data") or {}).get("aggregated_stats") or {}).get("saves")) or to_int(p.get("repin_count"))
    r.likes = sum(to_int(v) for v in (p.get("reaction_counts") or {}).values())
    r.comments = to_int(p.get("comment_count"))
    r.remote_thumb = _img(p) or r.remote_thumb
    r.video_url = _video(p)
    r.media_type = "video" if r.video_url else "image"
    r.images = [r.remote_thumb] if r.remote_thumb and not r.video_url else []
    r.is_niche = False  # kept out of the Instagram/TikTok breakout maths
    r.score = viral_score(r.saves * 20, r.likes, r.comments, r.posted_at)
    dress.apply(r)
    s.add(r)
    return r


def sync(log) -> str:
    with session_scope() as s:
        profiles = list((s.get(Setting, "pinterest_profiles") or Setting(value=PROFILES)).value)
        queries = list((s.get(Setting, "pinterest_queries") or Setting(value=QUERIES)).value)
    out = []
    for h in profiles:
        log(f"Pins from pinterest.com/{h}...")
        try:
            pins = sc.pinterest_user_pins(h)
        except Exception as e:
            out.append(f"{h}: failed ({str(e)[:60]})")
            continue
        with session_scope() as s:
            rows = [r for p in pins if (r := _upsert(s, p, "ours", h))]
            save_thumbs(rows)
        out.append(f"{h}: {len(rows)} of {len(pins)}")
    for q in queries:
        log(f"Pinterest search '{q}'...")
        try:
            pins = sc.pinterest_search(q)
        except Exception as e:
            out.append(f"'{q}': failed ({str(e)[:60]})")
            continue
        with session_scope() as s:
            rows = [r for p in pins if (r := _upsert(s, p, "hashtag", None, q))]
            save_thumbs(rows)
        out.append(f"'{q}': {len(rows)} of {len(pins)}")
    return "Pinterest (last 15 days): " + ", ".join(out)
