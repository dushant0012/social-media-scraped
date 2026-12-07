"""AI layer: per-reel analysis, our-vs-trending comparison, weekly content brief.
Uses Claude when ANTHROPIC_API_KEY is set, otherwise OpenAI."""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.config import BASE_DIR, get_settings
from app.db import session_scope
from app.models import Brief, Creator, OwnAd, Reel, ShortlistCreator
from app.services.common import median
from app.services.trends import trending_audio

FORMATS = ["try-on", "grwm", "transition", "pov", "haul", "styling-tips", "behind-the-scenes",
           "product-showcase", "before-after", "trend-dance", "testimonial", "other"]

ANALYZE_PROMPT = f"""You analyze Instagram Reels for TheDressOutlet, a US online store selling women's dresses
(prom, homecoming, formal, wedding guest, cocktail, evening). Given a reel's thumbnail, caption, audio and stats,
return ONLY a JSON object:
{{"hook": "what grabs attention in the first 1-3 seconds (best guess from thumbnail/caption)",
 "hook_type": "question|bold-claim|reveal|pov|text-overlay|trend-audio|problem-solution|other",
 "format": one of {FORMATS},
 "dress_category": "prom|homecoming|wedding-guest|formal|cocktail|casual|bridal|mixed|unknown",
 "cta": "call to action or null",
 "caption_style": "short|long|emoji-heavy|story|list",
 "why_it_works": "1-2 sentences",
 "improve": "1 concrete improvement"}}"""


def llm_enabled() -> bool:
    return provider() is not None


def provider() -> str | None:
    s = get_settings()
    if s.ai_provider != "auto":
        return s.ai_provider
    if shutil.which("claude"):
        return "claude_cli"  # the Claude Code account signed in on this machine
    return "anthropic" if s.anthropic_api_key else "openai" if s.openai_api_key else None


def _claude_cli(prompt: str, text: str, image: Path | None) -> str:
    """Run Claude through the signed-in Claude Code CLI (no API key needed)."""
    s = get_settings()
    args = ["claude", "-p", "--output-format", "json", "--system-prompt", prompt, "--model", s.claude_cli_model,
            "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence"]
    if image:
        args += ["--tools", "Read", "--allowedTools", "Read", "--add-dir", str(image.parent)]
        text = f"Reel thumbnail image: {image}\n(Read it first.)\n\n{text}"
    else:
        args += ["--tools", ""]
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}  # use the login, not a stale key
    exe = shutil.which("claude") or "claude"
    r = subprocess.run([exe, *args[1:]], input=text, capture_output=True, text=True, encoding="utf-8",
                       env=env, timeout=300, cwd=str(BASE_DIR / "data"))
    try:
        out = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"claude CLI failed: {(r.stderr or r.stdout)[:300]}")
    if out.get("is_error"):
        raise RuntimeError(f"claude CLI error: {str(out.get('result'))[:300]}")
    return out.get("result") or ""


def _llm(prompt: str, text: str, image_path: str | None = None, max_tokens: int = 1200) -> str:
    s = get_settings()
    # thumbnails aren't stored; fetch the image into a temp folder just for this call
    data = None
    if image_path and image_path.startswith("/api/img?u="):
        from urllib.parse import unquote
        from app.services.common import fetch_image
        data = fetch_image(unquote(image_path.split("u=", 1)[1]))
    p = provider()
    if p == "claude_cli":
        if not data:
            return _claude_cli(prompt, text, None)
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "thumb.jpg"
            f.write_bytes(data)
            return _claude_cli(prompt, text, f)
    img_b64 = base64.b64encode(data).decode() if data else None
    if p == "anthropic":
        import anthropic
        content: list = []
        if img_b64:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": img_b64}})
        content.append({"type": "text", "text": text})
        msg = anthropic.Anthropic(api_key=s.anthropic_api_key).messages.create(
            model=s.anthropic_model, max_tokens=max_tokens, system=prompt, messages=[{"role": "user", "content": content}])
        return "".join(b.text for b in msg.content if b.type == "text")
    if p == "openai":
        from openai import OpenAI
        content = [{"type": "text", "text": text}]
        if img_b64:
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}})
        r = OpenAI(api_key=s.openai_api_key).chat.completions.create(
            model=s.openai_model, max_tokens=max_tokens, response_format={"type": "json_object"},
            messages=[{"role": "system", "content": prompt}, {"role": "user", "content": content}])
        return r.choices[0].message.content or ""
    raise RuntimeError("No AI key. Add ANTHROPIC_API_KEY (or OPENAI_API_KEY) to backend/.env")


def _json(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    return json.loads(m.group(0)) if m else {}


def _reel_text(r: Reel) -> str:
    return json.dumps({"caption": r.caption[:1500], "audio": r.audio_title, "original_audio": r.audio_original,
                       "views": r.views, "likes": r.likes, "comments": r.comments, "shares": r.shares,
                       "saves": r.saves, "duration_s": r.duration_s, "owner": r.owner})


def dress_visible():
    from app.services.dress import visible
    return visible()


def analyze_reels(log, limit: int = 60) -> str:
    """Analyze our reels + top breakouts that are not analyzed yet."""
    with session_scope() as s:
        own = list(s.scalars(select(Reel).where(Reel.source == "own", Reel.analysis.is_(None)).limit(limit // 2)))
        trend = list(s.scalars(select(Reel).where(Reel.source.not_in(("own", "ours")), Reel.is_niche, dress_visible(), Reel.analysis.is_(None))
                               .order_by(Reel.outlier.desc(), Reel.score.desc()).limit(limit - len(own))))
        todo = [(r.id, _reel_text(r), r.thumbnail) for r in own + trend]
    def one(item):
        rid, text, thumb = item
        try:
            return rid, _json(_llm(ANALYZE_PROMPT, text, thumb, 600))
        except Exception as e:  # keep going; one bad reel shouldn't stop the batch
            log(f"Reel {rid}: analysis failed ({e})")
            return rid, None

    done = 0
    with ThreadPoolExecutor(4) as ex:
        for i, (rid, data) in enumerate(ex.map(one, todo), 1):
            if data:
                with session_scope() as s:
                    s.get(Reel, rid).analysis = data
                done += 1
            if i % 5 == 0:
                log(f"Analyzed {i}/{len(todo)} reels...")
    return f"Analyzed {done} of {len(todo)} reels."


# ---------------- comparison ----------------
def _profile(reels: list[Reel]) -> dict:
    if not reels:
        return {}
    fmt = Counter((r.analysis or {}).get("format", "unknown") for r in reels)
    hooks = Counter((r.analysis or {}).get("hook_type", "unknown") for r in reels)
    n = len(reels)
    return {
        "count": n,
        "median_views": int(median([r.views for r in reels])),
        "median_duration_s": round(median([r.duration_s or 0 for r in reels]), 1) or None,
        "trending_audio_pct": round(sum(1 for r in reels if r.audio_id and not r.audio_original) / n * 100),
        "median_caption_len": int(median([len(r.caption or "") for r in reels])),
        "median_hashtags": int(median([len(r.hashtags or []) for r in reels])),
        "top_formats": [{"name": k, "pct": round(v / n * 100)} for k, v in fmt.most_common(5)],
        "top_hooks": [{"name": k, "pct": round(v / n * 100)} for k, v in hooks.most_common(4)],
        "top_post_hours": [h for h, _ in Counter(r.posted_at.hour for r in reels if r.posted_at).most_common(3)],
    }


def comparison(s) -> dict:
    since = datetime.now(UTC) - timedelta(days=get_settings().content_days)
    own = list(s.scalars(select(Reel).where(Reel.source == "own", dress_visible())))
    trend = [r for r in s.scalars(select(Reel).where(Reel.source.not_in(("own", "ours")), Reel.is_niche, dress_visible()))
             if r.posted_at and (r.posted_at if r.posted_at.tzinfo else r.posted_at.replace(tzinfo=UTC)) >= since]
    breakouts = sorted(trend, key=lambda r: (r.outlier, r.score), reverse=True)[:50]
    return {"our_top": _profile([r for r in own if r.tier == "top"]),
            "our_bottom": _profile([r for r in own if r.tier == "bottom"]),
            "our_all": _profile(own),
            "trending": _profile(breakouts)}


# ---------------- weekly brief ----------------
BRIEF_PROMPT = """You are the head of social content for TheDressOutlet (US women's dresses: prom, homecoming,
formal, wedding guest, cocktail). Using the data (our reels vs trending niche reels, trending audio, our winning
ads, UGC creators), write a weekly content brief the boss can read in 2 minutes. Be specific and evidence-based:
cite numbers from the data. Return ONLY JSON:
{"headline": "one sentence summary of the week",
 "working": ["what works for us, with evidence", ...3-5],
 "gaps": [{"issue": "...", "evidence": "ours vs trending numbers", "fix": "..."}, ...3-5],
 "audio_picks": [{"title": "...", "artist": "...", "why": "..."}, ...up to 5],
 "reel_ideas": [{"title": "...", "format": "...", "hook": "exact first-3-seconds script/visual",
                 "shot_list": ["...", "..."], "audio": "...", "caption": "...", "hashtags": ["..."],
                 "dress_category": "...", "based_on": "which trend/our winner inspired it",
                 "example_ids": ["id of each reel from the data that inspired it, 1-2"]}, ...8],
 "ugc_picks": [{"username": "...", "why": "..."}, ...up to 3, prefer creator_shortlist list A],
 "ads_insight": "what our winning ads tell us (or null if no ad data)"}"""


def _reel_brief(r: Reel) -> dict:
    return {"id": r.id, "owner": r.owner, "views": r.views, "outlier": r.outlier, "caption": (r.caption or "")[:300],
            "audio": r.audio_title, "analysis": r.analysis}


def generate_brief(log) -> str:
    with session_scope() as s:
        comp = comparison(s)
        own = list(s.scalars(select(Reel).where(Reel.source == "own", dress_visible())))
        breakouts = list(s.scalars(select(Reel).where(Reel.source.not_in(("own", "ours")), Reel.is_niche, dress_visible())
                                   .order_by(Reel.outlier.desc(), Reel.score.desc()).limit(15)))
        ads = list(s.scalars(select(OwnAd).where(OwnAd.tier.is_not(None))))
        ugc = list(s.scalars(select(Creator).order_by(Creator.ugc_score.desc()).limit(8)))
        from app.services.shortlist import ordered
        short = [c for c in ordered(list(s.scalars(select(ShortlistCreator))))
                 if not c.based_in_iran and c.status in ("new", "shortlisted") and c.followers][:10]
        audio = trending_audio(s, limit=10)
        data = {
            "comparison": comp,
            "our_top_reels": [_reel_brief(r) for r in own if r.tier == "top"][:8],
            "our_bottom_reels": [_reel_brief(r) for r in own if r.tier == "bottom"][:5],
            "trending_breakouts": [_reel_brief(r) for r in breakouts],
            "trending_audio": [{k: a[k] for k in ("title", "artist", "recent", "accounts", "growth")} for a in audio],
            "winning_ads": [{"name": a.name, "body": a.body[:200], "roas": a.roas, "hook_rate": a.hook_rate,
                             "hold_rate": a.hold_rate, "spend": a.spend} for a in ads if a.tier == "top"],
            "losing_ads": [{"name": a.name, "roas": a.roas, "hook_rate": a.hook_rate} for a in ads if a.tier == "bottom"],
            "ugc_creators": [{"username": c.username, "followers": c.followers, "er": c.engagement_rate,
                              "score": c.ugc_score} for c in ugc],
            # boss's priority: Iranian creators abroad (list A) first, then other fashion creators (list B)
            "creator_shortlist": [{"username": c.handle, "list": c.group, "country": c.country, "followers": c.followers,
                                   "er": c.engagement_rate, "fit": c.fit_line[:160]} for c in short],
        }
    if not (data["trending_breakouts"] or data["our_top_reels"]):
        raise RuntimeError("Not enough data yet. Sync our reels and competitor/hashtag trends first.")
    log("Writing the brief with AI...")
    brief = _json(_llm(BRIEF_PROMPT, json.dumps(data, default=str)[:60000], max_tokens=4000))
    brief["comparison"] = comp
    brief["reel_ids"] = [r["id"] for r in data["trending_breakouts"]] + [r["id"] for r in data["our_top_reels"]]
    with session_scope() as s:
        s.add(Brief(payload=brief))
    return "Weekly brief ready."
