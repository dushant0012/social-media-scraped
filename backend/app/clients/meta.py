"""Meta Graph API client: our Instagram reels (organic) and our ads (Marketing API)."""
from __future__ import annotations

import time
from typing import Any

import httpx

from app.config import get_settings

REEL_METRICS = ["views", "reach", "likes", "comments", "shares", "saved", "total_interactions",
                "ig_reels_avg_watch_time", "ig_reels_video_view_total_time"]


class MetaError(RuntimeError):
    pass


class MetaClient:
    def __init__(self) -> None:
        self.s = get_settings()
        if not self.s.meta_ads_access_token:
            raise MetaError("META_ADS_ACCESS_TOKEN is empty in backend/.env")
        self.base = f"https://graph.facebook.com/{self.s.meta_api_version}"
        self.http = httpx.Client(timeout=60)

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict:
        p = {"access_token": self.s.meta_ads_access_token, **(params or {})}
        url = path if path.startswith("http") else f"{self.base}/{path.lstrip('/')}"
        for attempt in range(4):
            r = self.http.get(url, params=p if not path.startswith("http") else None)
            data = r.json()
            err = data.get("error") if isinstance(data, dict) else None
            if not err:
                return data
            # rate limit codes -> back off
            if err.get("code") in (4, 17, 32, 613, 80000, 80004) and attempt < 3:
                time.sleep(10 * (attempt + 1))
                continue
            raise MetaError(f"{err.get('message')} (code {err.get('code')})")
        raise MetaError("Meta API retry limit")

    def paginate(self, path: str, params: dict, max_items: int = 500) -> list[dict]:
        out: list[dict] = []
        data = self.get(path, params)
        while True:
            out.extend(data.get("data", []))
            nxt = data.get("paging", {}).get("next")
            if not nxt or len(out) >= max_items:
                return out[:max_items]
            data = self.get(nxt)

    # ---------- token check ----------
    def check(self) -> dict:
        result: dict[str, Any] = {"ok": False}
        perms = self.get("me/permissions").get("data", [])
        result["permissions"] = sorted(p["permission"] for p in perms if p.get("status") == "granted")
        try:
            dbg = self.get("debug_token", {"input_token": self.s.meta_ads_access_token}).get("data", {})
            result["token_type"] = dbg.get("type")
            result["expires_at"] = dbg.get("expires_at") or 0
        except MetaError as e:
            result["token_type"] = f"unknown ({e})"
        result["ig_account"] = None
        try:
            result["ig_account"] = self.find_ig_account()
        except MetaError as e:
            result["ig_error"] = str(e)
        needed = {"instagram_basic", "instagram_manage_insights", "pages_read_engagement"}
        result["missing_for_instagram"] = sorted(needed - set(result["permissions"]))
        result["has_ads"] = bool({"ads_read", "ads_management"} & set(result["permissions"]))
        result["ok"] = bool(result["ig_account"]) and not result["missing_for_instagram"]
        return result

    def find_ig_account(self) -> dict | None:
        if self.s.ig_business_account_id:
            d = self.get(self.s.ig_business_account_id, {"fields": "id,username,followers_count,media_count"})
            return d
        pages = self.get("me/accounts", {"fields": "name,instagram_business_account{id,username,followers_count,media_count}"})
        for pg in pages.get("data", []):
            if pg.get("instagram_business_account"):
                return pg["instagram_business_account"]
        return None

    # ---------- organic reels ----------
    def own_media(self, ig_id: str, limit: int = 300) -> list[dict]:
        fields = "id,caption,media_type,media_product_type,permalink,thumbnail_url,media_url,timestamp,like_count,comments_count"
        return self.paginate(f"{ig_id}/media", {"fields": fields, "limit": 50}, max_items=limit)

    def reel_insights(self, media_id: str) -> dict[str, float]:
        metrics = list(REEL_METRICS)
        while metrics:
            try:
                data = self.get(f"{media_id}/insights", {"metric": ",".join(metrics)})
                return {m["name"]: (m.get("values") or [{}])[0].get("value", 0) or 0 for m in data.get("data", [])}
            except MetaError as e:
                bad = next((m for m in metrics if m in str(e)), None)
                if not bad:
                    return {}
                metrics.remove(bad)  # metric unsupported for this media/version -> retry without it
        return {}

    # ---------- ads ----------
    def own_ads(self) -> list[dict]:
        fields = ("id,name,effective_status,created_time,creative{id,video_id,thumbnail_url,image_url,body,title,"
                  "effective_instagram_media_id,instagram_permalink_url,object_type}")
        return self.paginate(f"{self.s.ad_account}/ads", {"fields": fields, "limit": 100}, max_items=1000)

    def ad_insights(self, date_preset: str = "last_90d") -> list[dict]:
        fields = ("ad_id,spend,impressions,clicks,ctr,actions,action_values,purchase_roas,"
                  "video_thruplay_watched_actions,video_p25_watched_actions,video_p50_watched_actions,"
                  "video_p75_watched_actions,video_p100_watched_actions")
        return self.paginate(f"{self.s.ad_account}/insights",
                             {"level": "ad", "date_preset": date_preset, "fields": fields, "limit": 200},
                             max_items=5000)
