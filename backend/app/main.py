from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clients.meta import MetaClient, MetaError
from app.config import MEDIA_DIR, get_settings
from app.db import Base, engine, get_db
from app.models import Brief, Competitor, Creator, Job, OwnAd, Reel, Setting
from app.migrate import migrate
from app.seed import seed
from app.services import jobs
from app.services.ai import comparison, llm_enabled
from app.services.ai import provider as ai_provider
from app.services.dress import visible as dress_visible
from app.services.trends import trending_audio

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="TDO Content Intelligence")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")


@app.on_event("startup")
def startup() -> None:
    (MEDIA_DIR.parent / "data").mkdir(exist_ok=True)
    migrate()
    seed()
    jobs.mark_stale_on_boot()
    if get_settings().auto_sync_enabled:
        from apscheduler.schedulers.background import BackgroundScheduler
        sch = BackgroundScheduler(timezone=get_settings().timezone)
        sch.add_job(lambda: jobs.start("all"), "cron", hour=6, minute=0)
        sch.start()


# ---------------- serializers ----------------
def reel_out(r: Reel) -> dict:
    return {k: getattr(r, k) for k in (
        "id", "source", "owner", "url", "caption", "hashtags", "thumbnail", "posted_at", "duration_s", "views",
        "likes", "comments", "shares", "saves", "reach", "avg_watch_s", "audio_title", "audio_artist",
        "audio_original", "paid_partnership", "score", "outlier", "tier", "analysis", "hashtag", "competitor_id",
        "media_type", "platform", "dress_ok", "dress_note")} | {"images": [i for i in (r.images or []) if i]}


# ---------------- in-app playback ----------------
@app.get("/api/reels/{rid}")
def reel_detail(rid: str, db: Session = Depends(get_db)):
    r = db.get(Reel, rid)
    if not r:
        raise HTTPException(404)
    return reel_out(r)


def _fresh_video_url(rid: str) -> str | None:
    """CDN video links expire after a few days; ask Meta (our reels) or Apify (others) for a new one."""
    from app.clients import apify
    from app.clients.meta import MetaClient
    from app.db import session_scope
    with session_scope() as s:
        r = s.get(Reel, rid)
        if not r:
            return None
        try:
            if r.platform == "tiktok":
                from app.services.tiktok import fresh_video_url
                url = fresh_video_url(r.url)
            elif r.source == "own":
                url = MetaClient().get(r.id, {"fields": "media_url"}).get("media_url")
            else:
                # the reel scraper only takes usernames; the general scraper accepts a post link
                items = apify.run_actor("apify~instagram-scraper", {"directUrls": [r.url], "resultsType": "posts", "resultsLimit": 1}) if r.url else []
                url = next((i.get("videoUrl") for i in items if i.get("videoUrl")), None)
        except Exception:
            return None
        if url:
            r.video_url = url
        return url


def _open_upstream(url: str, rng: str | None):
    client = httpx.Client(timeout=30, follow_redirects=True)
    headers = {"User-Agent": "Mozilla/5.0", **({"Range": rng} if rng else {})}
    resp = client.send(client.build_request("GET", url, headers=headers), stream=True)
    if resp.status_code >= 400:
        resp.close(); client.close()
        return None, None
    return client, resp


@app.get("/api/reels/{rid}/stream")
def reel_stream(rid: str, request: Request, db: Session = Depends(get_db)):
    """Pass the reel's video straight from Instagram's CDN to the player. Nothing is saved to disk."""
    r = db.get(Reel, rid)
    if not r:
        raise HTTPException(404)
    rng = request.headers.get("range")
    client, resp = _open_upstream(r.video_url, rng) if r.video_url else (None, None)
    if not resp and (url := _fresh_video_url(rid)):
        client, resp = _open_upstream(url, rng)
    if not resp:
        raise HTTPException(404, "This video is no longer available.")

    def body():
        try:
            yield from resp.iter_bytes(64 * 1024)
        finally:
            resp.close(); client.close()

    keep = {k: v for k, v in resp.headers.items() if k.lower() in ("content-length", "content-range", "accept-ranges")}
    return StreamingResponse(body(), status_code=resp.status_code, media_type="video/mp4", headers=keep)


@app.get("/api/img")
def proxy_image(u: str):
    """Pass Instagram images through to the browser (IG CDN blocks hotlinking). Nothing is saved."""
    from urllib.parse import urlparse

    from app.services.common import fetch_image
    host = urlparse(u).hostname or ""
    if urlparse(u).scheme != "https" or not host.endswith(("cdninstagram.com", "fbcdn.net", "api.apify.com", "tiktokcdn-us.com", "tiktokcdn-eu.com", "tiktokcdn.com", "pinimg.com")):
        raise HTTPException(400, "Only Instagram, TikTok or Pinterest image links are allowed")
    data = fetch_image(u)
    if not data and host.endswith("pinimg.com") and "/originals/" in u:
        # Pinterest refuses some full-size links; the 736px copy of the same pin is always served as JPEG
        import re
        data = fetch_image(re.sub(r"\.(avif|webp|png|jpe?g)$", ".jpg", u.replace("/originals/", "/736x/")))
    if not data:
        raise HTTPException(404, "Image link expired. Update data to refresh it.")
    kind = ("image/avif" if data[4:12] in (b"ftypavif", b"ftypavis") else "image/webp" if data[8:12] == b"WEBP"
            else "image/png" if data[:4] == bytes([0x89, 0x50, 0x4E, 0x47]) else "image/jpeg")
    return Response(data, media_type=kind, headers={"Cache-Control": "private, max-age=86400"})


def row_out(o, cols=None) -> dict:
    return {c.name: getattr(o, c.name) for c in o.__table__.columns if not cols or c.name in cols}


# ---------------- status / overview ----------------
@app.get("/api/status")
def status(db: Session = Depends(get_db)):
    s = get_settings()
    last = {k: row_out(j) for k in jobs.JOBS
            if (j := db.scalar(select(Job).where(Job.kind == k).order_by(Job.id.desc()).limit(1)))}
    # "Update all data" runs every step under one job, so a newer finished "all" run supersedes old step results
    full = db.scalar(select(Job).where(Job.kind == "all", Job.status == "done").order_by(Job.id.desc()).limit(1))
    if full:
        for k, j in list(last.items()):
            if k != "all" and j["id"] < full.id:
                last[k] = {**j, "status": "done", "finished_at": full.finished_at, "message": "Updated with all data."}
    for k, j in list(last.items()):
        # a "key is empty" failure from before the key was added is stale; don't keep showing it as an error
        if j["status"] == "failed" and "is empty in backend/.env" in (j["message"] or ""):
            last[k] = {**j, "status": "stale", "message": "Not run since the keys were added. Press Run."}
    return {
        "keys": {"meta": bool(s.meta_ads_access_token), "meta_ad_account": bool(s.meta_ads_account_id),
                 "apify": bool(s.apify_token), "ai": llm_enabled(),
                 "ai_provider": {"claude_cli": "Claude Code account", "anthropic": "Claude API",
                                 "openai": "OpenAI"}.get(ai_provider() or "")},
        "last_jobs": last,
        "own_account": (db.get(Setting, "own_account") or Setting(value=None)).value,
    }


@app.get("/api/overview")
def overview(db: Session = Depends(get_db)):
    week = datetime.now(UTC) - timedelta(days=7)
    count = lambda q: db.scalar(select(func.count()).select_from(Reel).where(q)) or 0  # noqa: E731
    own = list(db.scalars(select(Reel).where(Reel.source == "own")))
    own_recent = [r for r in own if r.posted_at and r.posted_at.replace(tzinfo=r.posted_at.tzinfo or UTC) >= week]
    month = datetime.now(UTC) - timedelta(days=get_settings().content_days)
    breakouts = list(db.scalars(select(Reel).where(Reel.source != "own", Reel.is_niche, Reel.outlier >= 2, dress_visible(),
                                                   Reel.posted_at >= month)
                                .order_by(Reel.outlier.desc()).limit(12)))
    top_own = sorted(own_recent or own, key=lambda r: r.score, reverse=True)[:6]
    ads = list(db.scalars(select(OwnAd)))
    spend = sum(a.spend for a in ads)
    brief = db.scalar(select(Brief).order_by(Brief.id.desc()).limit(1))
    return {
        "kpis": {
            "own_reels": len(own), "own_reels_week": len(own_recent),
            "own_avg_views": int(sum(r.views for r in own) / len(own)) if own else 0,
            "trend_reels": count(Reel.source != "own"),
            "breakouts": count((Reel.source != "own") & Reel.is_niche & (Reel.outlier >= 2) & dress_visible() & (Reel.posted_at >= month)),
            "ugc_creators": db.scalar(select(func.count()).select_from(Creator)) or 0,
            "ad_spend_90d": round(spend, 2),
            "ad_roas_90d": round(sum(a.revenue for a in ads) / spend, 2) if spend else 0,
            "competitors_tracked": db.scalar(select(func.count()).select_from(Competitor)
                                             .where(Competitor.ig_handle.is_not(None), Competitor.active, Competitor.segment.not_in(("iran", "arab")))) or 0,
        },
        "breakouts": [reel_out(r) for r in breakouts],
        "own_week": [reel_out(r) for r in sorted(own_recent, key=lambda r: r.posted_at, reverse=True)],
        "top_own": [reel_out(r) for r in top_own],
        "audio": trending_audio(db, limit=5),
        "own_week_label": "this week" if own_recent else "recently",
        "own_week_median": int(sorted(r.views for r in own_recent)[len(own_recent) // 2]) if own_recent else None,
        "niche_median": comparison(db).get("trending", {}).get("median_views"),
        "gaps": (brief.payload.get("gaps") or [])[:3] if brief else [],
        "last_sync": (j.finished_at if (j := db.scalar(select(Job).where(Job.status == "done")
                                                     .order_by(Job.id.desc()).limit(1))) else None),
        "brief_headline": brief.payload.get("headline") if brief else None,
        "brief_date": brief.created_at if brief else None,
    }


# ---------------- our content ----------------
@app.get("/api/own/reels")
def own_reels(account: str | None = None, days: int | None = None, db: Session = Depends(get_db)):
    """Our reels: the Meta-linked account (source=own) plus our other accounts (source=ours), last 15 days by default."""
    days = days or get_settings().content_days
    since = datetime.now(UTC) - timedelta(days=days)
    q = select(Reel).where(Reel.source.in_(("own", "ours")), dress_visible(),
                           (Reel.posted_at >= since) | Reel.posted_at.is_(None))
    if account:
        q = q.where(Reel.owner == account.lower())
    return [reel_out(r) for r in db.scalars(q.order_by(Reel.posted_at.desc()))]


@app.get("/api/own/accounts")
def own_accounts(db: Session = Depends(get_db)):
    from app.services.ours import accounts
    since = datetime.now(UTC) - timedelta(days=get_settings().content_days)
    out = []
    for a in accounts(db):
        q = select(func.count()).select_from(Reel).where(Reel.owner == a["handle"].lower(), Reel.platform == a["platform"],
                                                         Reel.source.in_(("own", "ours")), dress_visible(), Reel.posted_at >= since)
        out.append(a | {"recent": db.scalar(q) or 0})
    db.commit()
    return out


@app.get("/api/own/ads")
def own_ads(db: Session = Depends(get_db)):
    return [row_out(a) for a in db.scalars(select(OwnAd).order_by(OwnAd.spend.desc()))]


# ---------------- trends ----------------
@app.get("/api/trends/reels")
def trend_reels(source: str | None = None, segment: str | None = None, days: int = 15,
                sort: str = "outlier", niche_only: bool = True, kind: str | None = None,
                platform: str | None = None, db: Session = Depends(get_db)):
    q = select(Reel).where(Reel.source.not_in(("own", "ours", "shortlist")), dress_visible())
    if source in ("iran", "arab"):
        q = q.where(Reel.media_type == "video")  # reels only
        if kind == "creators":
            q = q.where(Reel.competitor_id.is_not(None))
        elif kind == "hashtags":
            q = q.where(Reel.competitor_id.is_(None))
    if niche_only and platform != "pinterest":  # pins are kept out of the reel breakout maths but still shown here
        q = q.where(Reel.is_niche)
    if platform:
        q = q.where(Reel.platform == platform)
    if source:
        q = q.where(Reel.source == source)
    if segment:
        q = q.join(Competitor, Competitor.id == Reel.competitor_id).where(Competitor.segment == segment)
    since = datetime.now(UTC) - timedelta(days=days)
    q = q.where((Reel.posted_at >= since) | Reel.posted_at.is_(None))
    order = {"outlier": Reel.outlier.desc(), "views": Reel.views.desc(), "score": Reel.score.desc(),
             "recent": Reel.posted_at.desc()}.get(sort, Reel.outlier.desc())
    return [reel_out(r) for r in db.scalars(q.order_by(order).limit(200))]


@app.get("/api/trends/audio")
def audio(days: int = 14, region: str = "us", db: Session = Depends(get_db)):
    return trending_audio(db, days=days, limit=40, region=region)


@app.get("/api/compare")
def compare(db: Session = Depends(get_db)):
    return comparison(db)


# ---------------- UGC ----------------
@app.get("/api/ugc")
def ugc(db: Session = Depends(get_db)):
    from app.models import ShortlistCreator
    listed = set(db.scalars(select(ShortlistCreator.handle)))  # moved into List A/B: no longer a hashtag find
    out = []
    for c in db.scalars(select(Creator).order_by(Creator.ugc_score.desc())):
        if c.username in listed:
            continue
        d = row_out(c)
        sample = db.get(Reel, c.sample_reel_id) if c.sample_reel_id else None
        d["sample"] = reel_out(sample) if sample else None
        out.append(d)
    return out


class StatusIn(BaseModel):
    status: str


@app.patch("/api/ugc/{username}")
def ugc_status(username: str, body: StatusIn, db: Session = Depends(get_db)):
    c = db.get(Creator, username)
    if not c:
        raise HTTPException(404)
    c.status = body.status
    db.commit()
    return row_out(c)


# ---------------- competitors ----------------
@app.get("/api/competitors")
def competitors(db: Session = Depends(get_db)):
    from app.services import competitors as cs
    out = []
    for c in db.scalars(select(Competitor).order_by(Competitor.segment.desc(), Competitor.name)):
        st = cs.stats(db, c)
        st.pop("history")
        out.append(row_out(c) | st)
    return out


@app.get("/api/competitors/{cid}")
def competitor_detail(cid: int, db: Session = Depends(get_db)):
    """One brand: profile, numbers, growth history, best posts and every scraped post."""
    from app.services import competitors as cs
    c = db.get(Competitor, cid)
    if not c:
        raise HTTPException(404)
    since = datetime.now(UTC) - timedelta(days=get_settings().content_days)
    reels = list(db.scalars(select(Reel).where(Reel.competitor_id == cid, dress_visible(),
                                               (Reel.posted_at >= since) | Reel.posted_at.is_(None)).order_by(Reel.posted_at.desc())))
    now = datetime.now(UTC)
    def within(r, d):
        p = r.posted_at
        return bool(p) and (now - (p if p.tzinfo else p.replace(tzinfo=UTC))).days <= d
    def best(d):  # top 6 per platform
        ranked = sorted([r for r in reels if within(r, d)], key=lambda r: -r.views)
        return [reel_out(r) for p in ("instagram", "tiktok") for r in [x for x in ranked if x.platform == p][:6]]
    return row_out(c) | cs.stats(db, c) | {"tiktok": cs.stats(db, c, "tiktok"), "best_30": best(30), "best_90": best(90), "reels": [reel_out(r) for r in reels]}


class CompetitorIn(BaseModel):
    ig_handle: str | None = None
    verified: bool | None = None
    active: bool | None = None
    name: str | None = None
    segment: str | None = None
    website: str | None = None


@app.patch("/api/competitors/{cid}")
def update_competitor(cid: int, body: CompetitorIn, db: Session = Depends(get_db)):
    c = db.get(Competitor, cid)
    if not c:
        raise HTTPException(404)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(c, k, (v.strip().lstrip("@").lower() or None) if k == "ig_handle" else v)
    db.commit()
    return row_out(c)


@app.post("/api/competitors")
def add_competitor(body: CompetitorIn, db: Session = Depends(get_db)):
    c = Competitor(name=body.name or body.ig_handle or "New", segment=body.segment or "retail",
                   website=body.website or "", ig_handle=(body.ig_handle or "").lstrip("@").lower() or None,
                   verified=True)
    db.add(c)
    db.commit()
    return row_out(c)


# ---------------- hashtags ----------------
@app.get("/api/hashtags")
def get_hashtags(db: Session = Depends(get_db)):
    return (db.get(Setting, "hashtags") or Setting(value=[])).value


@app.put("/api/hashtags")
def put_hashtags(tags: list[str], db: Session = Depends(get_db)):
    clean = sorted({t.strip().lstrip("#").lower() for t in tags if t.strip()})
    db.merge(Setting(key="hashtags", value=clean))
    db.commit()
    return clean


# ---------------- brief ----------------
@app.get("/api/brief")
def latest_brief(db: Session = Depends(get_db)):
    b = db.scalar(select(Brief).order_by(Brief.id.desc()).limit(1))
    return brief_out(b, db) if b else None


def brief_out(b: Brief, db: Session) -> dict:
    ids = b.payload.get("reel_ids") or []
    rows = {r.id: r for r in db.scalars(select(Reel).where(Reel.id.in_(ids)))} if ids else {}
    return {"id": b.id, "created_at": b.created_at, **b.payload,
            "reels": [reel_out(rows[i]) for i in ids if i in rows]}


@app.get("/api/reels")
def reels_by_ids(ids: str, db: Session = Depends(get_db)):
    wanted = [i for i in ids.split(",") if i][:50]
    rows = {r.id: r for r in db.scalars(select(Reel).where(Reel.id.in_(wanted)))}
    return [reel_out(rows[i]) for i in wanted if i in rows]


@app.get("/api/briefs")
def briefs(db: Session = Depends(get_db)):
    return [{"id": b.id, "created_at": b.created_at, "headline": b.payload.get("headline")}
            for b in db.scalars(select(Brief).order_by(Brief.id.desc()).limit(20))]


@app.get("/api/briefs/{bid}")
def brief_by_id(bid: int, db: Session = Depends(get_db)):
    b = db.get(Brief, bid)
    if not b:
        raise HTTPException(404)
    return brief_out(b, db)


# ---------------- jobs ----------------
@app.post("/api/jobs/{kind}")
def run_job(kind: str):
    try:
        return {"job_id": jobs.start(kind)}
    except KeyError:
        raise HTTPException(404, f"Unknown job {kind}")
    except RuntimeError as e:
        raise HTTPException(409, str(e))


@app.get("/api/jobs")
def list_jobs(db: Session = Depends(get_db)):
    labels = {k: v[0] for k, v in jobs.JOBS.items()} | {"all": "Sync everything"}
    return [{**row_out(j), "label": labels.get(j.kind, j.kind)}
            for j in db.scalars(select(Job).order_by(Job.id.desc()).limit(40))]


# ---------------- meta check ----------------
@app.get("/api/meta/check")
def meta_check():
    try:
        return MetaClient().check()
    except MetaError as e:
        return {"ok": False, "error": str(e)}


# ---------------- creator shortlist ----------------
from app.models import ShortlistCreator  # noqa: E402
from app.services import shortlist as sl  # noqa: E402


def shortlist_out(c: ShortlistCreator, db: Session) -> dict:
    best = sl.best_reel(db, c)
    from sqlalchemy import inspect as sa_inspect
    fields = {a.key: getattr(c, a.key) for a in sa_inspect(ShortlistCreator).column_attrs}
    fields["list"] = fields.pop("group")
    return {**fields, "region": sl.region(c.country), "iranian": sl.iranian(c),
            "link": f"https://www.instagram.com/{c.handle}/", "best_reel": reel_out(best) if best else None,
            "top_reels": [reel_out(r) for r in sl.top_reels(db, c)]}


@app.get("/api/shortlist")
def shortlist_list(db: Session = Depends(get_db)):
    return [shortlist_out(c, db) for c in sl.ordered(list(db.scalars(select(ShortlistCreator))))]


@app.get("/api/shortlist/{handle}/reels")
def shortlist_reels(handle: str, db: Session = Depends(get_db)):
    rs = db.scalars(select(Reel).where(Reel.source == "shortlist", Reel.owner == handle.lower(), Reel.is_dress.is_(True))
                    .order_by(Reel.posted_at.desc()).limit(12))
    return [reel_out(r) for r in rs]


class ShortlistImport(BaseModel):
    text: str
    source: str = "upload"


@app.post("/api/shortlist/import")
def shortlist_import(body: ShortlistImport):
    return sl.import_csv(body.text, body.source)


class ShortlistAdd(BaseModel):
    handle: str
    list: str = "B"
    country: str = ""
    fit_line: str = ""


@app.post("/api/shortlist")
def shortlist_add(body: ShortlistAdd, db: Session = Depends(get_db)):
    h = sl._clean_handle(body.handle)
    if not h:
        raise HTTPException(400, "Enter an Instagram handle")
    c = db.get(ShortlistCreator, h) or ShortlistCreator(handle=h, source_files=["added by hand"])
    c.group, c.country, c.fit_line = body.list.upper()[:1] or "B", body.country or c.country, body.fit_line or c.fit_line
    db.add(c); db.commit()
    # fetch the new creator's profile and reels straight away, in the background
    import threading
    threading.Thread(target=sl.refresh, args=(lambda msg: None, [h]), daemon=True).start()
    return shortlist_out(c, db)


class ShortlistPatch(BaseModel):
    status: str | None = None
    notes: str | None = None
    list: str | None = None
    handle: str | None = None


@app.patch("/api/shortlist/{handle}")
def shortlist_patch(handle: str, body: ShortlistPatch, db: Session = Depends(get_db)):
    c = db.get(ShortlistCreator, handle)
    if not c:
        raise HTTPException(404)
    for k in ("status", "notes", "list"):
        if (v := getattr(body, k)) is not None:
            setattr(c, "group" if k == "list" else k, v)
    if body.handle and (new := sl._clean_handle(body.handle)) and new != c.handle:
        from sqlalchemy import inspect as sa_inspect
        data = {a.key: getattr(c, a.key) for a in sa_inspect(ShortlistCreator).column_attrs}
        db.delete(c); db.flush()
        c = ShortlistCreator(**{**data, "handle": new}); db.add(c)
    db.commit()
    return shortlist_out(c, db)


@app.delete("/api/shortlist/{handle}")
def shortlist_delete(handle: str, db: Session = Depends(get_db)):
    if c := db.get(ShortlistCreator, handle):
        db.delete(c); db.commit()
    return {"ok": True}


@app.get("/api/shortlist/export.csv")
def shortlist_export(db: Session = Depends(get_db)):
    import csv, io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["List", "Handle", "Link", "Platform", "City", "Country", "Followers", "Average views",
                "Engagement rate %", "Iranian", "Why they fit", "Best recent posts", "Fit score", "Flags", "Status"])
    for c in sl.ordered([c for c in db.scalars(select(ShortlistCreator)) if not c.based_in_iran]):
        best = sl.best_reel(db, c)
        w.writerow(["A: Iranian abroad" if c.group == "A" else "B: Other", "@" + c.handle, f"https://www.instagram.com/{c.handle}/",
                    c.platform, c.city, c.country, c.followers or "", c.avg_views or "", c.engagement_rate or "",
                    sl.iranian(c), c.fit_line, " ".join(r.url for r in sl.top_reels(db, c)), c.fit_score or "", "; ".join(c.flags or []), c.status])
    return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="creator_shortlist.csv"'})
