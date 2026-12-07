"""TikTok through the Brave browser on this PC, with the Browsec VPN extension for access (TikTok is blocked here).

Brave runs with its OWN automation profile (backend/.brave-tiktok-profile), never the everyday Brave profile:
no saved passwords or cookies are read, and the everyday Brave's proxy settings are left alone. The Browsec
extension's code is loaded from the installed copy and switched on inside the automation profile only.
Profile videos are read from the JSON TikTok's own pages load (item_list), so no TikTok login is needed.
Hashtag pages show no videos to logged-out visitors, so hashtags come from ScrapeCreators (1 credit per tag).
"""
from __future__ import annotations

import asyncio
import glob
import os
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from app.config import BASE_DIR
from app.db import session_scope
from app.services.common import save_thumbs

BRAVE = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
BROWSEC_ID = "omghfjlpggmjjaagoclmmobgdodcjboh"
PROFILE = BASE_DIR / ".brave-tiktok-profile"
US_TAGS = ["promdress", "homecomingdress", "weddingguestdress", "eveningdress", "formaldress"]
ARAB_TAGS = ["فساتين_سهرة", "فستان_سهرة", "فساتين_زفاف", "فستان_خطوبة"]
IRAN_TAGS = ["لباس_مجلسی", "لباس_شب", "لباس_نامزدی"]


def _ext_dir() -> str | None:
    found = sorted(glob.glob(os.path.expandvars(
        rf"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data\Default\Extensions\{BROWSEC_ID}\*")))
    return found[-1] if found else None


def to_apify(it: dict) -> dict:
    """TikTok web item -> the Apify clockworks shape tiktok._upsert expects."""
    a, st, v, m = it.get("author") or {}, it.get("stats") or {}, it.get("video") or {}, it.get("music") or {}
    tags = [{"name": t.get("hashtagName")} for t in it.get("textExtra") or [] if t.get("hashtagName")]
    tags += [{"name": c.get("title")} for c in it.get("challenges") or [] if c.get("title")]
    ct = it.get("createTime")
    return {
        "id": it.get("id"), "text": it.get("desc") or "",
        "authorMeta": {"name": a.get("uniqueId"), "fans": (it.get("authorStats") or {}).get("followerCount")},
        "createTimeISO": datetime.fromtimestamp(int(ct), UTC).isoformat() if ct else None,
        "playCount": st.get("playCount"), "diggCount": st.get("diggCount"), "commentCount": st.get("commentCount"),
        "shareCount": st.get("shareCount"), "collectCount": st.get("collectCount"),
        "videoMeta": {"duration": v.get("duration"), "coverUrl": v.get("cover") or v.get("originCover")},
        "webVideoUrl": f"https://www.tiktok.com/@{a.get('uniqueId')}/video/{it.get('id')}",
        "musicMeta": {"musicId": m.get("id"), "musicName": m.get("title"), "musicAuthor": m.get("authorName"),
                      "musicOriginal": m.get("original")},
        "hashtags": tags, "isAd": it.get("isAd"), "mediaUrls": [],
    }


async def _collect(targets: list[str], log, scrolls: int = 2) -> dict[str, list[dict]]:
    from playwright.async_api import async_playwright
    ext = _ext_dir()
    if not ext:
        raise RuntimeError("Browsec isn't installed in Brave's Default profile, so there's no VPN for TikTok.")
    out: dict[str, list[dict]] = {}
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            str(PROFILE), executable_path=BRAVE, headless=False,
            ignore_default_args=["--disable-extensions", "--disable-component-extensions-with-background-pages"],
            args=[f"--disable-extensions-except={ext}", f"--load-extension={ext}", "--window-position=-32000,-32000",
                  "--disable-blink-features=AutomationControlled"])
        try:
            await asyncio.sleep(3)
            pop = await ctx.new_page()
            await pop.goto(f"chrome-extension://{BROWSEC_ID}/popup/popup.html")
            await pop.wait_for_timeout(3000)
            # first run only: accept the extension's terms inside the automation profile, then switch the VPN on
            await pop.evaluate("""() => { const t = document.querySelector('first-start-agree-terms-conditions');
                if (t) { const b = [...t.querySelectorAll('button')].pop(); if (b) b.click(); } }""")
            await pop.wait_for_timeout(1500)
            started = await pop.evaluate("""() => { const b = [...document.querySelectorAll('button')]
                .find(x => /start vpn/i.test(x.innerText)); if (b) { b.click(); return true } return false }""")
            log("Browsec VPN switched on in the automation profile." if started else "Browsec VPN already on.")
            await pop.wait_for_timeout(8000)
            page = await ctx.new_page()
            bucket: list[dict] = []

            async def on_resp(r):
                if "/api/post/item_list" in r.url or "/api/challenge/item_list" in r.url:
                    try:
                        bucket.extend((await r.json()).get("itemList") or [])
                    except Exception:
                        pass
            page.on("response", on_resp)
            empties = 0
            for t in targets:
                bucket.clear()
                url = f"https://www.tiktok.com/@{t[1:]}" if t.startswith("@") else f"https://www.tiktok.com/tag/{quote(t)}"
                if empties >= 3:
                    out[t] = []
                    continue  # TikTok is answering with empty lists (bot check); the rest use the fallback
                for attempt in range(2):  # TikTok sometimes answers the first load with an empty list
                    try:
                        await page.goto(url, timeout=60000, wait_until="domcontentloaded")
                        await page.wait_for_timeout(8000 + attempt * 4000)
                        for _ in range(scrolls):
                            await page.mouse.wheel(0, 4000)
                            await page.wait_for_timeout(3000)
                    except Exception as e:
                        log(f"{t}: {str(e)[:100]}")
                    if bucket:
                        break
                out[t] = list(bucket)
                empties = 0 if bucket else empties + 1
                log(f"{t}: {len(bucket)} videos")
        finally:
            await ctx.close()
    return out


def aweme_to_apify(x: dict) -> dict:
    """ScrapeCreators / TikTok app item (aweme) -> the Apify clockworks shape."""
    a, st, v, m = x.get("author") or {}, x.get("statistics") or {}, x.get("video") or {}, x.get("music") or {}
    urls = (v.get("cover") or v.get("origin_cover") or {}).get("url_list") or []
    # TikTok lists a HEIC copy first; browsers can't show HEIC, so take the JPEG copy when there is one
    cover = [next((u for u in urls if ".jpeg" in u.split("?")[0] or ".jpg" in u.split("?")[0]), urls[0] if urls else None)]
    ct = x.get("create_time")
    dur = v.get("duration")
    return {
        "id": x.get("aweme_id"), "text": x.get("desc") or "",
        "authorMeta": {"name": a.get("unique_id"), "fans": a.get("follower_count")},
        "createTimeISO": datetime.fromtimestamp(int(ct), UTC).isoformat() if ct else None,
        "playCount": st.get("play_count"), "diggCount": st.get("digg_count"), "commentCount": st.get("comment_count"),
        "shareCount": st.get("share_count"), "collectCount": st.get("collect_count"),
        "videoMeta": {"duration": round(dur / 1000) if dur and dur > 1000 else dur, "coverUrl": cover[0]},
        "webVideoUrl": x.get("share_url") or f"https://www.tiktok.com/@{a.get('unique_id')}/video/{x.get('aweme_id')}",
        "musicMeta": {"musicId": m.get("id_str") or m.get("id"), "musicName": m.get("title"), "musicAuthor": m.get("author"),
                      "musicOriginal": m.get("is_original_sound") or m.get("is_original")},
        "hashtags": [{"name": t.get("hashtag_name")} for t in x.get("text_extra") or [] if t.get("hashtag_name")],
        "isAd": x.get("is_ads"), "mediaUrls": ((v.get("play_addr") or {}).get("url_list") or [])[:1],  # plays without a login
    }


def hashtag_items(tag: str, log) -> list[dict]:
    from app.clients import scrapecreators as sc
    try:
        d = sc.get("/v1/tiktok/search/hashtag", {"hashtag": tag})
    except Exception as e:
        log(f"#{tag}: {str(e)[:100]}")
        return []
    items = [aweme_to_apify(x) for x in d.get("aweme_list") or []]
    log(f"#{tag}: {len(items)} videos")
    return items


def profile_items(handle: str, log) -> list[dict]:
    """Fallback when TikTok gives the browser an empty list (its bot check): ScrapeCreators, 1 credit per profile."""
    from app.clients import scrapecreators as sc
    try:
        d = sc.get("/v3/tiktok/profile/videos", {"handle": handle, "sort_by": "latest"})
    except Exception as e:
        log(f"@{handle}: {str(e)[:100]}")
        return []
    return [aweme_to_apify(x) for x in d.get("aweme_list") or []]


def collect(targets: list[str], log) -> dict[str, list[dict]]:
    PROFILE.mkdir(exist_ok=True)
    return asyncio.run(_collect(targets, log))


def sync(log) -> str:
    """Our TikTok accounts, competitor TikToks and US / Arab / Iran dress hashtags, last 15 days, dresses only."""
    from sqlalchemy import select
    from app.models import Competitor
    from app.services import tiktok
    from app.services.ours import accounts
    with session_scope() as s:
        ours = [a["handle"].lower() for a in accounts(s) if a["platform"] == "tiktok"]
        comps = {c.tt_handle.lower(): c.id for c in s.scalars(select(Competitor).where(
            Competitor.active.is_(True), Competitor.tt_handle.is_not(None), Competitor.segment.not_in(("iran", "arab"))))}
    groups = {**{f"@{h}": ("ours", None, None) for h in ours},
              **{f"@{h}": ("competitor", cid, None) for h, cid in comps.items()},
              **{t: ("hashtag", None, t) for t in US_TAGS}, **{t: ("arab", None, t) for t in ARAB_TAGS},
              **{t: ("iran", None, t) for t in IRAN_TAGS}}
    profiles = [t for t in groups if t.startswith("@")]
    try:
        got = {k: [to_apify(i) for i in v] for k, v in collect(profiles, log).items()}
    except Exception as e:  # Brave/VPN problem: everything goes through the fallback
        log(f"Brave run failed ({str(e)[:100]}); using ScrapeCreators.")
        got = {}
    via_brave = [t for t in profiles if got.get(t)]
    for t in profiles:
        if not got.get(t):
            got[t] = profile_items(t[1:], log)
    for t in [t for t in groups if not t.startswith("@")]:
        got[t] = hashtag_items(t, log)
    counts: dict[str, int] = {}
    for target, items in got.items():
        source, cid, tag = groups[target]
        with session_scope() as s:
            rows = []
            for d in items:
                if target.startswith("@") and (d["authorMeta"]["name"] or "").lower() != target[1:]:
                    continue
                if (r := tiktok._upsert(s, d, source, cid, tag)) and (r.source == source or source == "competitor"):
                    rows.append(r)
            save_thumbs(rows)
        counts[source] = counts.get(source, 0) + len(rows)
    with session_scope() as s:
        tiktok._outliers(s)
    empty = [t for t, v in got.items() if not v]
    note = f" Nothing loaded for {', '.join(empty[:8])}." if empty else ""
    note += f" Brave loaded {len(via_brave)} of {len(profiles)} profiles; the rest came from ScrapeCreators."
    return "TikTok via Brave (last 15 days): " + ", ".join(f"{k} {v}" for k, v in counts.items()) + "." + note
