"""Configuration loader for environment variables and discovery sources."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

DEFAULT_KEYWORDS = [
    "퀴즈",
    "경품",
    "이벤트",
    "응모",
    "포인트",
    "기프티콘",
    "선착순",
    "캐시워크",
    "토스",
    "오퀴즈",
    "가입",
    "쿠폰",
    "카카오채널",
    "채널추가",
    "네이버페이",
    "적립",
    "증정",
    "무료",
    "혜택",
    "할인",
    "신규",
    "짠테크",
]


@dataclass
class SourceConfig:
    """Represents a single target discovery source."""

    name: str
    type: str
    url: str
    enabled: bool = True
    link_selector: str = "a"
    filter_by_keywords: bool = True


@dataclass
class AppConfig:
    """Application runtime configuration."""

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    keywords: list[str] = field(default_factory=lambda: list(DEFAULT_KEYWORDS))
    poll_interval_seconds: int = 300
    db_path: Path = Path("data/state.db")
    gemini_api_key: str = ""
    sources: list[SourceConfig] = field(default_factory=list)


def load_sources(sources_path: Path) -> list[SourceConfig]:
    """Load discovery sources from a YAML file."""
    if not sources_path.exists():
        return []
    with sources_path.open("r", encoding="utf-8") as f:
        raw: dict[str, Any] = yaml.safe_load(f) or {}

    sources: list[SourceConfig] = []
    for item in raw.get("sources", []):
        if not isinstance(item, dict):
            continue
        url = str(item.get("url", "")).strip()
        if not url:
            continue
        sources.append(
            SourceConfig(
                name=str(item.get("name", url)),
                type=str(item.get("type", "rss")).lower(),
                url=url,
                enabled=bool(item.get("enabled", True)),
                link_selector=str(item.get("link_selector", "a")),
                filter_by_keywords=bool(item.get("filter_by_keywords", True)),
            )
        )
    return sources


def load_config(
    env_path: Path | None = None,
    sources_path: Path | None = None,
) -> AppConfig:
    """Load configuration from .env and sources.yaml."""
    if env_path is None:
        env_path = Path(".env")
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)
    else:
        load_dotenv(override=False)

    raw_keywords = os.getenv("DISCOVERY_KEYWORDS", "")
    keywords = (
        [k.strip() for k in raw_keywords.split(",") if k.strip()]
        if raw_keywords.strip()
        else list(DEFAULT_KEYWORDS)
    )

    try:
        poll_interval = int(os.getenv("POLL_INTERVAL_SECONDS", "300"))
    except ValueError:
        poll_interval = 300

    db_path = Path(os.getenv("DB_PATH", "data/state.db"))
    resolved_sources_path = sources_path or Path("sources.yaml")

    return AppConfig(
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        keywords=keywords,
        poll_interval_seconds=max(30, poll_interval),
        db_path=db_path,
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        sources=load_sources(resolved_sources_path),
    )
