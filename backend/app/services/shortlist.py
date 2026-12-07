"""Creator shortlist: import the research bot's CSVs, enrich with Instagram numbers, score and order them."""
from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.clients import apify
from app.db import session_scope
from app.models import Reel, ShortlistCreator
from app.services.common import median, pick, save_thumb, to_int
from app.services.trends import _upsert_reel

# boss's country order for List A; anything else sorts after
COUNTRY_ORDER = ["USA", "Canada", "UK", "Europe", "UAE", "Turkey"]
EUROPE = {"germany", "france", "netherlands", "sweden", "italy", "spain", "austria", "belgium", "denmark",
          "norway", "switzerland", "ireland", "portugal", "finland", "poland", "greece", "europe"}
_COUNTRY_ALIASES = {"us": "USA", "usa": "USA", "united states": "USA", "uk": "UK", "united kingdom": "UK",
                    "england": "UK", "london": "UK", "canada": "Canada", "uae": "UAE", "dubai": "UAE",
                    "united arab emirates": "UAE", "turkey": "Turkey", "türkiye": "Turkey", "istanbul": "Turkey"}

_PERSIAN = re.compile(r"[؀-ۿ]")
_IRAN_BASED = re.compile(r"\b(tehran|mashhad|shiraz|isfahan|esfahan|karaj|tabriz|qom|ahvaz|kermanshah|iran)\b|"
                         r"تهران|مشهد|شیراز|اصفهان|کرج|تبریز|قم|اهواز|کرمانشاه|\+98|\b09\d{9}\b", re.I)
_LIVES_ABROAD = re.compile(r"\b(la|los angeles|nyc|new york|toronto|london|dubai|berlin|istanbul|usa|canada|uk|"
                           r"vancouver|miami|san diego|houston|dallas|hamburg|munich|paris)\b", re.I)
_CATEGORY = re.compile(r"fashion|style|outfit|dress|gown|beauty|makeup|lifestyle|party|event|wedding|prom|"
                       r"model|grwm|ootd|مد|استایل|لباس", re.I)


def region(country: str) -> str:
    c = (country or "").strip().lower()
    if c in EUROPE:
        return "Europe"
    return _COUNTRY_ALIASES.get(c, country.strip() if country else "")


def _clean_handle(h: str) -> str:
    h = (h or "").strip().lstrip("@").lower()
    m = re.search(r"instagram\.com/([A-Za-z0-9_.]+)", h)
    return (m.group(1) if m else h).strip("/").lower()


def import_csv(text: str, source: str) -> dict:
    """Merge a bot CSV into the shortlist by handle. Measured and team fields are never overwritten."""
    added = updated = bad = 0
    with session_scope() as s:
        for row in csv.DictReader(io.StringIO(text)):
            h = _clean_handle(row.get("handle") or row.get("profile_link") or "")
            if not h or h == "verify" or not re.fullmatch(r"[a-z0-9_.]{2,30}", h):
                h = f"needs-handle-{abs(hash(row.get('creator', ''))) % 100000}"
                bad += 1
            c = s.get(ShortlistCreator, h)
            if not c:
                c = ShortlistCreator(handle=h, source_files=[])
                s.add(c)
                added += 1
            else:
                updated += 1
            val = lambda *keys: next((row[k].strip() for k in keys if row.get(k) and row[k].strip()), "")
            c.name = val("creator") or c.name
            c.group = (val("list") or c.group or "B").upper()[:1]
            c.tier = val("priority", "tier") or c.tier
            c.platform = val("platform") or c.platform or "Instagram"
            c.city = val("city") or c.city
            c.country = val("country") or c.country
            c.iranian_note = val("iranian") or c.iranian_note
            c.category = val("fit_category", "category") or c.category
            c.fit_line = val("why_they_fit", "fit_rationale") or c.fit_line
            if source not in (c.source_files or []):
                c.source_files = [*(c.source_files or []), source]
            if c.followers is None and (f := val("followers")).replace(",", "").isdigit():
                c.followers = int(f.replace(",", ""))
    return {"added": added, "updated": updated, "needs_handle": bad}


def _score(c: ShortlistCreator) -> tuple[float, list[str]]:
    flags = []
    er = c.engagement_rate or 0
    f = c.followers or 0
    # engagement expected to fall with size: 4% for small, ~1.5% for 500K+
    target = 4.0 if f < 50_000 else 2.5 if f < 500_000 else 1.5
    s = min(er / target, 1.5) / 1.5 * 35
    rpw = c.reels_per_week or 0
    s += min(rpw / 2, 1) * 20
    reach = (c.avg_views or 0) / f if f else 0
    s += min(reach, 1) * 20
    s += 15 if _CATEGORY.search(f"{c.category} {c.fit_line} {c.bio}") else 5
    if c.group == "B" and re.search(r"uae|dubai|lebanon|turkey|qatar|saudi|kuwait|middle east", f"{c.country} {c.city}", re.I):
        s += 10
    if er and er < 1 and f < 500_000:
        flags.append("Low engagement")
    if c.reels_per_week is not None and rpw < 1:
        flags.append("Posts rarely")
    if c.private:
        flags.append("Private account")
    if c.based_in_iran:
        flags.append("Based in Iran")
    if c.not_found:
        flags.append("Not found on Instagram")
    return round(s, 1), flags


_DRESS_WORDS = re.compile(r"(dress|dresses|gown|gowns|prom|bridal|bride|wedding guest|cocktail|maxi|midi|mini dress|"
                          r"corset dress|slip dress|bodycon|formal|evening wear)|لباس|پیراهن", re.I)
DRESS_PROMPT = """You check Instagram reels for a women's dress shop. Look at the thumbnail image and caption.
Answer true only if the reel shows a woman wearing a dress or gown (party, evening, prom, wedding guest,
cocktail, mini, midi, maxi, bodycon, bridal). Answer false for anything else: tops, jeans, suits, swimwear,
makeup-only, food, travel, talking head without a dress. Return ONLY JSON: {"dress": true} or {"dress": false}"""


def classify_dress(log, ids: list[str] | None = None) -> int:
    """Mark shortlist reels as dress / not dress. Caption keywords first, AI vision for the rest."""
    from concurrent.futures import ThreadPoolExecutor

    from app.services.ai import _json, _llm
    with session_scope() as s:
        q = select(Reel).where(Reel.source == "shortlist", Reel.is_dress.is_(None))
        todo = [(r.id, r.caption or "", r.thumbnail) for r in s.scalars(q) if not ids or r.id in ids]
    if not todo:
        return 0

    def one(item):
        rid, cap, thumb = item
        if _DRESS_WORDS.search(cap):
            return rid, True
        try:
            return rid, bool(_json(_llm(DRESS_PROMPT, f"Caption: {cap[:800]}", thumb, 50)).get("dress"))
        except Exception as e:  # keep going; unknown stays unchecked and is retried next time
            log(f"Reel {rid}: check failed ({str(e)[:80]})")
            return rid, None

    with ThreadPoolExecutor(4) as ex:
        for i, (rid, ok) in enumerate(ex.map(one, todo), 1):
            if ok is not None:
                with session_scope() as s:
                    s.get(Reel, rid).is_dress = ok
            if i % 20 == 0:
                log(f"Checked {i} of {len(todo)} reels for dresses...")
    return len(todo)


def _pick_best(s) -> None:
    """Best recent post = most-viewed DRESS reel from the last 60 days (else any dress reel)."""
    now = datetime.now(UTC)
    for c in s.scalars(select(ShortlistCreator)):
        rs = list(s.scalars(select(Reel).where(Reel.source == "shortlist", Reel.owner == c.handle, Reel.is_dress.is_(True))))
        aware = lambda d: d if not d or d.tzinfo else d.replace(tzinfo=UTC)
        recent = [r for r in rs if r.posted_at and aware(r.posted_at) >= now - timedelta(days=60)] or rs
        c.best_reel_id = max(recent, key=lambda r: r.views).id if recent else None


def refresh(log, only: list[str] | None = None) -> str:
    """Pull profiles + latest reels from Instagram and recompute every measured field."""
    with session_scope() as s:
        handles = [c.handle for c in s.scalars(select(ShortlistCreator))
                   if not c.handle.startswith("needs-handle") and (not only or c.handle in only)]
    if not handles:
        return "No creators yet. Upload a creator list first."

    profiles: dict[str, dict] = {}
    for i in range(0, len(handles), 20):
        log(f"Reading profiles {i + 1}-{min(i + 20, len(handles))} of {len(handles)}...")
        for p in apify.profiles(handles[i:i + 20]):
            profiles[(p.get("username") or "").lower()] = p

    reels: dict[str, list[dict]] = defaultdict(list)
    public = [h for h in handles if h in profiles and not profiles[h].get("private")]
    for i in range(0, len(public), 5):
        batch = public[i:i + 5]
        log(f"Reading reels for {', '.join('@' + h for h in batch)}...")
        try:
            items = apify.profile_reels(batch, 12)
        except apify.ApifyError as e:
            log(f"Skipped {', '.join(batch)}: {str(e)[:120]}")
            continue
        with session_scope() as s:
            for it in items:
                owner = (pick(it, "ownerUsername", "owner.username", default="") or "").lower()
                if owner in batch and (r := _upsert_reel(s, it, "shortlist")):
                    r.source = "shortlist"
                    r.thumbnail = save_thumb(r.remote_thumb)
                    reels[owner].append({"id": r.id, "views": r.views, "likes": r.likes, "comments": r.comments,
                                         "posted": r.posted_at, "caption": r.caption or ""})

    now = datetime.now(UTC)
    done = 0
    with session_scope() as s:
        for c in s.scalars(select(ShortlistCreator)):
            if c.handle not in handles:
                continue
            p = profiles.get(c.handle)
            c.not_found = p is None
            if p:
                c.full_name = p.get("fullName") or c.full_name
                c.bio = p.get("biography") or ""
                c.private = bool(p.get("private"))
                c.followers = to_int(p.get("followersCount")) or c.followers
                c.profile_pic = save_thumb(p.get("profilePicUrlHD") or p.get("profilePicUrl"))
                if (city := (p.get("businessAddress") or {}).get("city_name") if isinstance(p.get("businessAddress"), dict) else None):
                    c.city = c.city or city
            rs = reels.get(c.handle, [])
            aware = lambda d: d if not d or d.tzinfo else d.replace(tzinfo=UTC)
            recent = [r for r in rs if r["posted"] and aware(r["posted"]) >= now - timedelta(days=60)] or rs
            if recent:
                c.avg_views = int(median([r["views"] for r in recent if r["views"]] or [0]))
                if c.followers:
                    c.engagement_rate = round(median([(r["likes"] + r["comments"]) / c.followers * 100 for r in recent]), 2)
                last30 = [r for r in rs if r["posted"] and aware(r["posted"]) >= now - timedelta(days=30)]
                c.reels_per_week = round(len(last30) / 4.3, 1)
            text = f"{c.bio} " + " ".join(r["caption"] for r in rs)
            c.farsi_detected = bool(_PERSIAN.search(text))
            # based in Iran only if the profile says so and nothing points abroad
            c.based_in_iran = bool(_IRAN_BASED.search(c.bio or "")) and not _LIVES_ABROAD.search(f"{c.bio} {c.city}") \
                and region(c.country) not in COUNTRY_ORDER
            c.fit_score, c.flags = _score(c)
            c.last_refreshed = now
            done += 1
    log("Checking which reels show dresses...")
    classify_dress(log)
    with session_scope() as s:
        _pick_best(s)
    return f"Refreshed {done} creators ({len(profiles)} profiles found, {sum(map(len, reels.values()))} reels)."


def iranian(c: ShortlistCreator) -> str:
    note = (c.iranian_note or "").lower()
    if note == "yes":
        return "Yes"
    if c.farsi_detected:
        return "Likely"
    return "No" if note == "no" else "Verify"


def ordered(rows: list[ShortlistCreator]) -> list[ShortlistCreator]:
    def key(c: ShortlistCreator):
        rank = COUNTRY_ORDER.index(region(c.country)) if region(c.country) in COUNTRY_ORDER else len(COUNTRY_ORDER)
        return (0 if c.group == "A" else 1, rank if c.group == "A" else 0, -(c.fit_score or 0), c.handle)
    return sorted(rows, key=key)


def best_reel(s, c: ShortlistCreator) -> Reel | None:
    return s.get(Reel, c.best_reel_id) if c.best_reel_id else None


def top_reels(s, c: ShortlistCreator, n: int = 3) -> list[Reel]:
    """Up to n dress reels: most-viewed from the last 60 days first, then the newest other dress reels."""
    rs = list(s.scalars(select(Reel).where(Reel.source == "shortlist", Reel.owner == c.handle, Reel.is_dress.is_(True))))
    cutoff = datetime.now(UTC) - timedelta(days=60)
    aware = lambda d: d if not d or d.tzinfo else d.replace(tzinfo=UTC)
    recent = sorted([r for r in rs if r.posted_at and aware(r.posted_at) >= cutoff], key=lambda r: -r.views)
    rest = sorted([r for r in rs if r not in recent], key=lambda r: aware(r.posted_at) or cutoff, reverse=True)
    return (recent + rest)[:n]
