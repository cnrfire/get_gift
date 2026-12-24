"""Automatic target discovery and quiz answer hint extraction."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from urllib.parse import urljoin

import feedparser
import requests
from bs4 import BeautifulSoup

from src.classifier import classify_event, extract_deadline
from src.config import AppConfig, SourceConfig

logger = logging.getLogger(__name__)

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}

ANSWER_PATTERNS = [
    re.compile(r"정답\s*[:：은는]\s*['\"\[\(]([가-힣A-Za-z0-9 ]{1,30})['\"\]\)]"),
    re.compile(r"정답\s*[:：은는]\s*([가-힣A-Za-z0-9]{1,30})"),
    re.compile(r"\[정답\]\s*([가-힣A-Za-z0-9]{1,30})"),
]


@dataclass
class DiscoveredEvent:
    """Represents a discovered quiz/giveaway event."""

    title: str
    url: str
    source_name: str
    summary: str = ""
    matched_keywords: list[str] | None = None
    answer_hint: str = ""
    category: str = "추첨"
    deadline: str = ""


def _clean_html(raw_html: str) -> str:
    """Strip HTML tags and normalize whitespace."""
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    return " ".join(soup.get_text(" ", strip=True).split())


def extract_answer_hint(text: str, gemini_api_key: str = "") -> str:
    """Extract a potential quiz answer from text using regex, or Gemini if configured."""
    for pattern in ANSWER_PATTERNS:
        match = pattern.search(text)
        if match:
            candidate = match.group(1).strip(" .,!?:;\"'")
            if candidate:
                return candidate

    if gemini_api_key and text.strip():
        return _ask_gemini_for_hint(text, gemini_api_key)

    return ""


def _ask_gemini_for_hint(text: str, api_key: str) -> str:
    """Optionally ask Gemini API to extract quiz answer or prize summary."""
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={api_key}"
    )
    prompt = (
        "다음 앱테크/퀴즈 이벤트 글에서 1) 예상 정답(글에 명시되었거나 유추 가능한 경우만)과 "
        "2) 경품/포인트 혜택을 한국어 한 줄로 간결히 추출해줘. 정답을 모르면 '정답 미상'이라고 적어.\n\n"
        f"{text[:1500]}"
    )
    try:
        resp = requests.post(
            endpoint,
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=10,
        )
        if resp.ok:
            data = resp.json()
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return str(parts[0].get("text", "")).strip()
    except requests.RequestException as exc:
        logger.debug("Gemini hint request failed: %s", exc)
    return ""


def _match_keywords(text: str, keywords: list[str]) -> list[str]:
    """Return keywords that appear in the text (case-insensitive)."""
    lowered = text.lower()
    return [kw for kw in keywords if kw.lower() in lowered]


def _fetch_rss_source(source: SourceConfig, config: AppConfig) -> list[DiscoveredEvent]:
    """Parse an RSS/Atom feed and return keyword-matched events."""
    events: list[DiscoveredEvent] = []
    try:
        resp = requests.get(source.url, headers=REQUEST_HEADERS, timeout=15)
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
    except requests.RequestException as exc:
        logger.warning("RSS source '%s' fetch failed: %s", source.name, exc)
        return events

    for entry in feed.entries:
        title = _clean_html(str(entry.get("title", "")))
        link = str(entry.get("link", "")).strip()
        summary = _clean_html(str(entry.get("summary", "") or entry.get("description", "")))
        if not title or not link:
            continue

        combined = f"{title}\n{summary}"
        matched = _match_keywords(combined, config.keywords)
        if not matched:
            continue

        hint = extract_answer_hint(combined, config.gemini_api_key)
        events.append(
            DiscoveredEvent(
                title=title,
                url=link,
                source_name=source.name,
                summary=summary[:250],
                matched_keywords=matched,
                answer_hint=hint,
                category=classify_event(title, summary),
                deadline=extract_deadline(combined),
            )
        )
    return events


def _fetch_html_source(source: SourceConfig, config: AppConfig) -> list[DiscoveredEvent]:
    """Scrape links from an HTML index page and filter by keywords."""
    events: list[DiscoveredEvent] = []
    try:
        resp = requests.get(source.url, headers=REQUEST_HEADERS, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
    except requests.RequestException as exc:
        logger.warning("HTML source '%s' fetch failed: %s", source.name, exc)
        return events

    seen_urls: set[str] = set()
    for anchor in soup.select(source.link_selector):
        href = anchor.get("href")
        if not href:
            continue
        title = " ".join(anchor.get_text(" ", strip=True).split())
        if len(title) < 4:
            continue
        full_url = urljoin(source.url, str(href))
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)
        matched = _match_keywords(title, config.keywords)
        if source.filter_by_keywords and not matched:
            continue

        events.append(
            DiscoveredEvent(
                title=title,
                url=full_url,
                source_name=source.name,
                matched_keywords=matched,
                answer_hint=extract_answer_hint(title, config.gemini_api_key),
                category=classify_event(title),
                deadline=extract_deadline(title),
            )
        )
    return events


def discover_targets(config: AppConfig) -> list[DiscoveredEvent]:
    """Run target discovery across all enabled sources."""
    discovered: list[DiscoveredEvent] = []
    enabled_sources = [s for s in config.sources if s.enabled]
    for idx, source in enumerate(enabled_sources):
        if idx > 0:
            time.sleep(1.0)
        if source.type == "rss":
            discovered.extend(_fetch_rss_source(source, config))
        elif source.type == "html":
            discovered.extend(_fetch_html_source(source, config))
        else:
            logger.warning("Unsupported source type '%s' for '%s'", source.type, source.name)
    return discovered
