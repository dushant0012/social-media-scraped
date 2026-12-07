from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
MEDIA_DIR = BASE_DIR / "media"
THUMBS_DIR = MEDIA_DIR / "thumbs"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    meta_ads_access_token: str = ""
    meta_ads_account_id: str = ""
    ig_business_account_id: str = ""
    meta_api_version: str = "v23.0"

    apify_token: str = ""
    scrapecreators_api_key: str = ""

    # auto = signed-in Claude Code CLI if installed, else Anthropic key, else OpenAI key
    ai_provider: str = "auto"  # auto | claude_cli | anthropic | openai
    claude_cli_model: str = "sonnet"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"

    database_url: str = "sqlite:///./data/tdo_content.db"
    reels_per_competitor: int = 12
    reels_per_hashtag: int = 30
    trend_days: int = 15
    content_days: int = 15  # only posts from the last N days are pulled and shown
    timezone: str = "America/New_York"
    auto_sync_enabled: bool = False
    video_cache_gb: float = 5

    @property
    def ad_account(self) -> str:
        acc = self.meta_ads_account_id.strip()
        return acc if acc.startswith("act_") else f"act_{acc}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
