"""Apify actors for scraping public Instagram data (competitors, hashtags, creator profiles)."""
from __future__ import annotations

from typing import Any

import httpx

from app.config import get_settings

REEL_ACTOR = "apify~instagram-reel-scraper"
HASHTAG_ACTOR = "apify~instagram-hashtag-scraper"
PROFILE_ACTOR = "apify~instagram-profile-scraper"


class ApifyError(RuntimeError):
    pass


def run_actor(actor: str, payload: dict[str, Any], timeout_s: int = 300) -> list[dict]:
    token = get_settings().apify_token
    if not token:
        raise ApifyError("APIFY_TOKEN is empty in backend/.env")
    url = f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"
    r = httpx.post(url, params={"token": token, "timeout": timeout_s}, json=payload, timeout=timeout_s + 30)
    if r.status_code >= 400:
        raise ApifyError(f"Apify {actor} failed: {r.status_code} {r.text[:300]}")
    data = r.json()
    return [d for d in data if isinstance(d, dict) and not d.get("error")] if isinstance(data, list) else []


def profile_reels(handles: list[str], per_profile: int) -> list[dict]:
    return run_actor(REEL_ACTOR, {"username": handles, "resultsLimit": per_profile})


def hashtag_reels(tags: list[str], per_tag: int) -> list[dict]:
    return run_actor(HASHTAG_ACTOR, {"hashtags": tags, "resultsType": "reels", "resultsLimit": per_tag})


def profiles(handles: list[str]) -> list[dict]:
    return run_actor(PROFILE_ACTOR, {"usernames": handles})


TIKTOK_ACTOR = "clockworks~tiktok-scraper"
# videos are copied to Apify storage so they play in the dashboard (TikTok links need cookies)
_TT = {"shouldDownloadVideos": True, "shouldDownloadCovers": True}


def tiktok_profiles(handles: list[str], per_profile: int) -> list[dict]:
    return run_actor(TIKTOK_ACTOR, {"profiles": handles, "resultsPerPage": per_profile, **_TT}, timeout_s=600)


def tiktok_hashtags(tags: list[str], per_tag: int) -> list[dict]:
    return run_actor(TIKTOK_ACTOR, {"hashtags": tags, "resultsPerPage": per_tag, **_TT}, timeout_s=600)


def tiktok_video(url: str) -> list[dict]:
    return run_actor(TIKTOK_ACTOR, {"postURLs": [url], **_TT})
