from datetime import UTC, date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def now() -> datetime:
    return datetime.now(UTC)


class Competitor(Base):
    __tablename__ = "competitors"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    segment: Mapped[str] = mapped_column(String(20))  # retail | wholesale
    website: Mapped[str] = mapped_column(String(300), default="")
    ig_handle: Mapped[str | None] = mapped_column(String(80), nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    followers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    posts_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bio: Mapped[str] = mapped_column(Text, default="")
    profile_pic: Mapped[str | None] = mapped_column(Text, nullable=True)
    tt_handle: Mapped[str | None] = mapped_column(String(80), nullable=True)
    tt_followers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tt_synced: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_synced: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CompetitorSnapshot(Base):
    """One reading of a brand's profile per platform per day, so growth can be charted."""

    __tablename__ = "competitor_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    competitor_id: Mapped[int] = mapped_column(ForeignKey("competitors.id"), index=True)
    platform: Mapped[str] = mapped_column(String(20), default="instagram")
    day: Mapped[date] = mapped_column(Date, index=True)
    followers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    posts: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Reel(Base):
    """Any reel: ours (source=own) or scraped (competitor / hashtag)."""

    __tablename__ = "reels"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source: Mapped[str] = mapped_column(String(20), index=True)  # own | competitor | hashtag
    platform: Mapped[str] = mapped_column(String(20), default="instagram", index=True)  # instagram | tiktok
    competitor_id: Mapped[int | None] = mapped_column(ForeignKey("competitors.id"), nullable=True)
    hashtag: Mapped[str | None] = mapped_column(String(80), nullable=True)
    owner: Mapped[str] = mapped_column(String(80), index=True, default="")
    url: Mapped[str] = mapped_column(String(400), default="")
    caption: Mapped[str] = mapped_column(Text, default="")
    hashtags: Mapped[list] = mapped_column(JSON, default=list)
    thumbnail: Mapped[str | None] = mapped_column(String(400), nullable=True)  # local /media path
    remote_thumb: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    views: Mapped[int] = mapped_column(Integer, default=0)
    likes: Mapped[int] = mapped_column(Integer, default=0)
    comments: Mapped[int] = mapped_column(Integer, default=0)
    shares: Mapped[int] = mapped_column(Integer, default=0)
    saves: Mapped[int] = mapped_column(Integer, default=0)
    reach: Mapped[int] = mapped_column(Integer, default=0)
    avg_watch_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    audio_id: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    audio_title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    audio_artist: Mapped[str | None] = mapped_column(String(200), nullable=True)
    audio_original: Mapped[bool] = mapped_column(Boolean, default=False)
    paid_partnership: Mapped[bool] = mapped_column(Boolean, default=False)
    is_niche: Mapped[bool] = mapped_column(Boolean, default=True)
    score: Mapped[float] = mapped_column(Float, default=0)
    outlier: Mapped[float] = mapped_column(Float, default=0)
    tier: Mapped[str | None] = mapped_column(String(10), nullable=True)  # top | bottom (own reels)
    analysis: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    media_type: Mapped[str] = mapped_column(String(20), default="video")  # video | image | carousel
    images: Mapped[list] = mapped_column(JSON, default=list)  # for photo / carousel posts
    is_dress: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # AI check: woman wearing a dress
    dress_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # dress filter: False = hidden as not dress
    dress_note: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_watched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Creator(Base):
    __tablename__ = "creators"
    username: Mapped[str] = mapped_column(String(80), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200), default="")
    followers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bio: Mapped[str] = mapped_column(Text, default="")
    email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    external_url: Mapped[str | None] = mapped_column(String(400), nullable=True)
    reel_count: Mapped[int] = mapped_column(Integer, default=0)
    median_views: Mapped[int] = mapped_column(Integer, default=0)
    engagement_rate: Mapped[float] = mapped_column(Float, default=0)
    ugc_score: Mapped[float] = mapped_column(Float, default=0)
    sample_reel_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="new")  # new|shortlisted|contacted|partnered|rejected
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class OwnAd(Base):
    __tablename__ = "own_ads"
    ad_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(30), default="")
    created_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    body: Mapped[str] = mapped_column(Text, default="")
    thumbnail: Mapped[str | None] = mapped_column(String(400), nullable=True)
    ig_media_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    permalink: Mapped[str | None] = mapped_column(String(400), nullable=True)
    is_video: Mapped[bool] = mapped_column(Boolean, default=False)
    spend: Mapped[float] = mapped_column(Float, default=0)
    impressions: Mapped[int] = mapped_column(Integer, default=0)
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    ctr: Mapped[float] = mapped_column(Float, default=0)
    video_3s: Mapped[int] = mapped_column(Integer, default=0)
    thruplays: Mapped[int] = mapped_column(Integer, default=0)
    p25: Mapped[int] = mapped_column(Integer, default=0)
    p50: Mapped[int] = mapped_column(Integer, default=0)
    p75: Mapped[int] = mapped_column(Integer, default=0)
    p100: Mapped[int] = mapped_column(Integer, default=0)
    purchases: Mapped[float] = mapped_column(Float, default=0)
    revenue: Mapped[float] = mapped_column(Float, default=0)
    roas: Mapped[float] = mapped_column(Float, default=0)
    hook_rate: Mapped[float] = mapped_column(Float, default=0)
    hold_rate: Mapped[float] = mapped_column(Float, default=0)
    tier: Mapped[str | None] = mapped_column(String(10), nullable=True)


class Brief(Base):
    __tablename__ = "briefs"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    payload: Mapped[dict] = mapped_column(JSON)


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="running")  # running|done|failed
    message: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[dict | list] = mapped_column(JSON)


class ShortlistCreator(Base):
    """Creators for outreach, from the research bot's lists, enriched with real Instagram numbers."""
    __tablename__ = "shortlist_creators"
    handle: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), default="")
    group: Mapped[str] = mapped_column("list", String(2), default="B")  # A = Iranian abroad, B = others
    tier: Mapped[str] = mapped_column(String(20), default="")
    platform: Mapped[str] = mapped_column(String(60), default="Instagram")
    city: Mapped[str] = mapped_column(String(120), default="")
    country: Mapped[str] = mapped_column(String(60), default="")
    iranian_note: Mapped[str] = mapped_column(String(20), default="")
    category: Mapped[str] = mapped_column(String(120), default="")
    fit_line: Mapped[str] = mapped_column(Text, default="")
    source_files: Mapped[list] = mapped_column(JSON, default=list)
    # measured
    full_name: Mapped[str] = mapped_column(String(160), default="")
    bio: Mapped[str] = mapped_column(Text, default="")
    profile_pic: Mapped[str | None] = mapped_column(String(600), nullable=True)
    private: Mapped[bool] = mapped_column(Boolean, default=False)
    followers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avg_views: Mapped[int | None] = mapped_column(Integer, nullable=True)
    engagement_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    reels_per_week: Mapped[float | None] = mapped_column(Float, nullable=True)
    best_reel_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    farsi_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    based_in_iran: Mapped[bool] = mapped_column(Boolean, default=False)
    not_found: Mapped[bool] = mapped_column(Boolean, default=False)
    fit_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    flags: Mapped[list] = mapped_column(JSON, default=list)
    last_refreshed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # team
    status: Mapped[str] = mapped_column(String(20), default="new")
    notes: Mapped[str] = mapped_column(Text, default="")
