"""Dress-only filter: keep prom, evening, homecoming, wedding-guest, bridal and party dresses; hide everything else.

Each reel gets dress_ok = True (dress), False (not a dress: hidden) or None (caption says nothing either way).
Captions and hashtags decide first; the AI dress check (thumbnail + caption) settles the unclear ones.
Rows are never deleted, only hidden from the dashboard.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import and_, or_, select

from app.db import session_scope
from app.models import Reel

# clearly a dress, in English, Spanish, Turkish, Arabic and Persian
_CORE = (r"dress|dresses|gown|gowns|ballgown|vestido|abiye|elbise|robe de soir"
         r"|فستان|فساتين|فستاني|سواريه|لباس[_ ]?مجلسی|لباس[_ ]?شب|لباس[_ ]?عروس|لباس[_ ]?نامزدی|پیراهن")
_POS = re.compile(
    _CORE + r"|\bprom(?!o)|\bhoco\b|homecoming|bridal|bride\b|brides\b|bridesmaid|wedding ?guest|weddingdress|quince|quincea[ñn]era"
    r"|\bxv\b|mother ?of ?the ?bride|\bmob\b|\bmaxi\b|\bmidi\b|minidress|mini dress|corset|sequin|tulle|\bgala\b|red ?carpet"
    r"|pageant|cocktail ?dress|cocktail ?attire|evening ?wear|eveningwear|formal ?wear|formalwear|\bformal\b|couture|sherri ?hill|jovani|mac ?duggal"
    r"|kaftan|caftan|jalabiya|سهرة|زفاف|عروس|خطوبة|مجلسی|نامزدی|مزون",
    re.I)
_CORE_RE = re.compile(_CORE, re.I)
_NEG = re.compile(
    r"recipe|cooking|food|foodie|restaurant|burger|pizza|coffee|meme|funny|prank|comedy|skincare|skin ?care|serum"
    r"|makeup|make ?up|\bmua\b|riasan|hairstyle|makeup tutorial|nail art|\bnails\b|hair ?tutorial|haircut|sneakers?|\bshoes\b|handbags?|\bbags?\b|\bpurse"
    r"|menswear|\bmen'?s\b|\bsuits?\b|tuxedo|\bjeans\b|denim|\bpants\b|trousers|\bshorts\b|swim ?suits?|swimwear|bikini"
    r"|lingerie|\bgym\b|workout|activewear|leggings|hoodie|sweatshirt|real estate|crypto|perfume|fragrance|cologne"
    r"|طبخ|وصفة|مطعم|مكياج|عطر|أحذية|احذية|حقائب|شنط|رجالي|عباية|عبايات|حجاب"
    r"|مانتو|کیف|کفش|شلوار|مردانه|آقایان|بچگانه|کودک|حجاب|روسری|شال|چادر|عبا|اکسسوری|ادکلن|عطر|آرایش|میکاپ|آشپزی|غذا",
    re.I)
_DRESS_CATS = {"prom", "homecoming", "wedding-guest", "formal", "cocktail", "bridal"}
# our own accounts only sell dresses: a caption that says nothing either way still counts as dress content
_TRUSTED_SOURCES = ("own", "ours")


def judge(caption: str | None, hashtags: list | None, hashtag: str | None = None, is_dress: bool | None = None,
          analysis: dict | None = None) -> tuple[bool | None, str]:
    """(dress_ok, reason). None = unclear from the text alone."""
    if is_dress is True:
        return True, "AI: dress"
    if is_dress is False:
        return False, "AI: not a dress"
    # the search word / hashtag a post was found under doesn't count: the post itself has to be about a dress
    text = " ".join([caption or "", " ".join(hashtags or [])]).replace("_", " ")
    pos, neg = _POS.search(text), _NEG.search(text)
    cat = (analysis or {}).get("dress_category")
    if pos and not neg:
        return True, f"mentions '{pos.group(0)}'"
    if pos and neg:
        core = _CORE_RE.search(text)
        return (True, f"mentions '{core.group(0)}'") if core else (False, f"about '{neg.group(0)}', not a dress")
    if neg:
        return False, f"about '{neg.group(0)}'"
    if cat in _DRESS_CATS:
        return True, f"AI category {cat}"
    if cat == "casual":
        return False, "AI category casual"
    return None, "caption unclear"


def visible():
    """SQL filter for the dashboard: dresses, plus unclear posts from our own accounts. Competitor and trending
    posts must be confirmed as dresses by caption/hashtags or by the AI check."""
    return or_(Reel.dress_ok.is_(True), and_(Reel.dress_ok.is_(None), Reel.source.in_(_TRUSTED_SOURCES)))


def apply(r: Reel) -> None:
    r.dress_ok, r.dress_note = judge(r.caption, r.hashtags, r.hashtag, r.is_dress, r.analysis)


def refresh(log, ai_limit: int = 500) -> str:
    """Re-check every stored reel (shortlist reels have their own check), then ask the AI about unclear ones
    from the last 15 days."""
    from datetime import UTC, datetime, timedelta
    from app.config import get_settings
    since = datetime.now(UTC) - timedelta(days=get_settings().content_days)
    with session_scope() as s:
        before = {r.id: r.dress_ok for r in s.scalars(select(Reel).where(Reel.source != "shortlist"))}
        for r in s.scalars(select(Reel).where(Reel.source != "shortlist")):
            apply(r)
            if r.dress_ok is False:
                r.is_niche = False
    with session_scope() as s:
        todo = [(r.id, r.caption or "", r.thumbnail) for r in s.scalars(
            select(Reel).where(Reel.source != "shortlist", Reel.dress_ok.is_(None), Reel.is_dress.is_(None),
                               Reel.posted_at >= since)
            .order_by(Reel.views.desc()).limit(ai_limit))]
    checked = 0
    from app.services.ai import llm_enabled
    if todo and llm_enabled():
        from app.services.ai import _json, _llm
        from app.services.shortlist import DRESS_PROMPT
        log(f"AI dress check on {len(todo)} unclear reels...")

        def one(item):
            rid, cap, thumb = item
            try:
                return rid, bool(_json(_llm(DRESS_PROMPT, f"Caption: {cap[:800]}", thumb, 50)).get("dress"))
            except Exception as e:  # unknown stays unclear and is retried next run
                log(f"Reel {rid}: check failed ({str(e)[:80]})")
                return rid, None

        with ThreadPoolExecutor(4) as ex:
            for i, (rid, ok) in enumerate(ex.map(one, todo), 1):
                if ok is None:
                    continue
                checked += 1
                with session_scope() as s:
                    r = s.get(Reel, rid)
                    r.is_dress = ok
                    apply(r)
                    if r.dress_ok is False:
                        r.is_niche = False
                if i % 25 == 0:
                    log(f"AI checked {i} of {len(todo)}...")
    with session_scope() as s:
        rows = list(s.scalars(select(Reel).where(Reel.source != "shortlist")))
        hidden = sum(1 for r in rows if not (r.dress_ok or (r.dress_ok is None and r.source in _TRUSTED_SOURCES)))
        newly = sum(1 for r in rows if r.dress_ok is False and before.get(r.id) is not False)
    return f"Dress check: {len(rows) - hidden} shown, {hidden} hidden as not dress ({newly} newly hidden). AI checked {checked}."
