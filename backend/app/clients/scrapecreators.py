"""ScrapeCreators API (key SCRAPECREATORS_API_KEY): Instagram profile reels/posts and Pinterest, 1 credit per call.

Instagram items are reshaped to look like the Apify reel scraper's output, so the same save code handles both.
"""
from __future__ import annotations

from typing import Any

import httpx

from app.config import get_settings

BASE = "https://api.scrapecreators.com"


class ScrapeCreatorsError(RuntimeError):
    pass


def get(path: str, params: dict[str, Any], timeout: int = 180) -> dict:
    key = get_settings().scrapecreators_api_key
    if not key:
        raise ScrapeCreatorsError("SCRAPECREATORS_API_KEY is empty in backend/.env")
    r = httpx.get(BASE + path, params=params, headers={"x-api-key": key}, timeout=timeout)
    if r.status_code >= 400:
        raise ScrapeCreatorsError(f"ScrapeCreators {path} failed: {r.status_code} {r.text[:200]}")
    return r.json()


def credits() -> int | None:
    try:
        return get("/v1/credit-balance", {}).get("creditCount")
    except Exception:
        return None


def _first_url(versions: Any) -> str | None:
    if isinstance(versions, dict):
        versions = versions.get("candidates")
    for v in versions or []:
        if isinstance(v, dict) and v.get("url"):
            return v["url"]
    return None


def ig_to_apify(m: dict) -> dict:
    """One Instagram media object (private-API shape) -> Apify reel-scraper shape."""
    m = m.get("media", m)
    cap = m.get("caption")
    cap = (cap or {}).get("text") if isinstance(cap, dict) else (cap or "")
    music = ((m.get("clips_metadata") or {}).get("music_info") or {}).get("music_asset_info") or {}
    orig = (m.get("clips_metadata") or {}).get("original_sound_info")
    mt = str(m.get("media_type") or "")
    video = _first_url(m.get("video_versions"))
    code = m.get("code")
    user = m.get("user") or m.get("owner") or {}
    children = [_first_url(c.get("image_versions2")) for c in m.get("carousel_media") or []]
    return {
        "id": str(m.get("pk") or str(m.get("id") or "").split("_")[0]),
        "shortCode": code,
        "url": (f"https://www.instagram.com/reel/{code}/" if video else f"https://www.instagram.com/p/{code}/") if code else "",
        "caption": cap or "",
        "timestamp": m.get("created_at") or m.get("taken_at"),
        "videoDuration": m.get("video_duration"),
        "videoPlayCount": m.get("ig_play_count") or m.get("play_count") or m.get("view_count"),
        "likesCount": m.get("like_count"),
        "commentsCount": m.get("comment_count"),
        "displayUrl": m.get("display_uri") or _first_url(m.get("image_versions2")) or next((c for c in children if c), None),
        "videoUrl": video,
        "images": [c for c in children if c],
        "type": "Video" if video or mt == "2" else "Sidecar" if mt == "8" else "Image",
        "ownerUsername": (user.get("username") or "").lower(),
        "ownerFullName": user.get("full_name"),
        "musicInfo": {"audio_id": music.get("audio_cluster_id") or music.get("audio_asset_id"),
                      "song_name": music.get("title"), "artist_name": music.get("display_artist"),
                      "uses_original_audio": bool(orig)} if (music or orig) else {},
    }


def search_to_apify(x: dict) -> dict:
    """One /v2/instagram/reels/search result -> Apify reel-scraper shape."""
    music = x.get("clips_music_attribution_info") or {}
    return {
        "id": str(x.get("id") or ""), "shortCode": x.get("shortcode"), "url": x.get("url") or "",
        "caption": x.get("caption") or "", "timestamp": x.get("taken_at"), "videoDuration": x.get("video_duration"),
        "videoPlayCount": x.get("video_view_count") or x.get("video_play_count"), "likesCount": x.get("like_count"),
        "commentsCount": x.get("comment_count"), "displayUrl": x.get("display_url") or x.get("thumbnail_src"),
        "videoUrl": x.get("video_url"), "type": "Video" if x.get("is_video", True) else "Image",
        "ownerUsername": ((x.get("owner") or {}).get("username") or "").lower(),
        "isPaidPartnership": x.get("is_paid_partnership"),
        "musicInfo": {"audio_id": music.get("audio_id"), "song_name": music.get("song_name"),
                      "artist_name": music.get("artist_name"), "uses_original_audio": music.get("uses_original_audio")},
    }


def ig_search_reels(query: str, date_posted: str = "last-week") -> list[dict]:
    """Recent reels matching a keyword (Google-indexed, best effort), 1 credit per page."""
    return [search_to_apify(x) for x in get("/v2/instagram/reels/search", {"query": query, "date_posted": date_posted}).get("reels") or []]


def ig_reels(handle: str) -> list[dict]:
    """Latest public reels of a profile (one page, ~12)."""
    return [ig_to_apify(i) for i in get("/v1/instagram/user/reels", {"handle": handle}).get("items") or []]


def ig_posts(handle: str) -> list[dict]:
    """Latest public posts (photos, carousels and videos) of a profile."""
    d = get("/v2/instagram/user/posts", {"handle": handle})
    return [ig_to_apify(i) for i in d.get("items") or d.get("posts") or []]


def ig_profile(handle: str) -> dict:
    return ((get("/v1/instagram/profile", {"handle": handle, "trim": "true"}).get("data") or {}).get("user")) or {}


# ---------------- Pinterest ----------------
def pinterest_user_pins(handle: str) -> list[dict]:
    d = get("/v1/pinterest/user/pins", {"handle": handle})
    return d.get("pins") or d.get("items") or d.get("data") or []


def pinterest_search(query: str) -> list[dict]:
    d = get("/v1/pinterest/search", {"query": query, "trim": "true"})
    return d.get("pins") or d.get("items") or d.get("data") or []
