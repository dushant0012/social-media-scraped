"""Run sync jobs in background threads and record their status in the jobs table."""
from __future__ import annotations

import logging
import threading
from datetime import UTC, datetime

from sqlalchemy import select

from app.db import session_scope
from app.models import Job
from app.services import ai, own, ours, dress, pinterest, tiktok_brave, shortlist, trends, competitors, tiktok

log = logging.getLogger("jobs")

JOBS = {
    "own_reels": ("Our Instagram reels", own.sync_own_reels),
    "own_ads": ("Our Meta ads", own.sync_own_ads),
    "competitors": ("Competitor reels", trends.sync_competitors),
    "hashtags": ("Hashtag trends", trends.sync_hashtags),
    "iran": ("Iran reels", trends.sync_iran),
    "arab": ("Arab reels", trends.sync_arab),
    "ours": ("Our other accounts", ours.sync),
    "dress_check": ("Dress-only check", dress.refresh),
    "pinterest": ("Pinterest pins", pinterest.sync),
    "tiktok_brave": ("TikTok via Brave", tiktok_brave.sync),
    "ugc": ("UGC creators", trends.sync_ugc),
    "snapshot": ("Competitor profiles", competitors.snapshot),
    "tiktok_competitors": ("Competitor TikToks", tiktok.sync_competitors),
    "tiktok_trends": ("TikTok trends", tiktok.sync_trends),
    "shortlist": ("Refresh creator shortlist", shortlist.refresh),
    "resolve_handles": ("Find competitor handles", trends.resolve_handles),
    "analyze": ("AI reel analysis", ai.analyze_reels),
    "brief": ("Weekly brief", ai.generate_brief),
}
# "Sync everything" order
PIPELINE = ["own_reels", "ours", "own_ads", "competitors", "snapshot", "tiktok_brave", "hashtags", "pinterest", "ugc", "dress_check", "analyze", "brief"]
_lock = threading.Lock()


def _run(job_id: int, kind: str) -> None:
    def progress(msg: str) -> None:
        log.info("[%s] %s", kind, msg)
        try:
            with session_scope() as s:
                s.get(Job, job_id).message = msg
        except Exception:  # a progress note must never fail the job
            log.warning("could not save progress for job %s", job_id)

    status, msg = "done", ""
    try:
        msg = JOBS[kind][1](progress)
    except Exception as e:  # surface every failure to the UI
        log.exception("job %s failed", kind)
        status, msg = "failed", f"{type(e).__name__}: {e}"
    with session_scope() as s:
        j = s.get(Job, job_id)
        j.status, j.message, j.finished_at = status, msg, datetime.now(UTC)


def is_running(kind: str) -> bool:
    with session_scope() as s:
        return bool(s.scalar(select(Job.id).where(Job.kind == kind, Job.status == "running")))


def start(kind: str) -> int:
    with _lock:
        if kind not in JOBS and kind != "all":
            raise KeyError(kind)
        if is_running(kind):
            raise RuntimeError(f"{kind} is already running")
        with session_scope() as s:
            j = Job(kind=kind, message="Starting...")
            s.add(j)
            s.flush()
            job_id = j.id
    target = _run_all if kind == "all" else _run
    threading.Thread(target=target, args=(job_id, kind), daemon=True).start()
    return job_id


def _run_all(job_id: int, _kind: str) -> None:
    results = []
    for k in PIPELINE:
        with session_scope() as s:
            s.get(Job, job_id).message = f"Running: {JOBS[k][0]}..."
            sub = Job(kind=k, message="Starting...")
            s.add(sub)
            s.flush()
            sid = sub.id
        _run(sid, k)
        with session_scope() as s:
            sj = s.get(Job, sid)
            results.append(f"{JOBS[k][0]}: {'✓' if sj.status == 'done' else '✗'}")
    with session_scope() as s:
        j = s.get(Job, job_id)
        j.status, j.message, j.finished_at = "done", " · ".join(results), datetime.now(UTC)


def mark_stale_on_boot() -> None:
    """Threads die with the server; mark leftover running jobs as failed."""
    with session_scope() as s:
        for j in s.scalars(select(Job).where(Job.status == "running")):
            j.status, j.message = "failed", "Server restarted while running"
