"""Telegram Bot notification formatter and sender."""

from __future__ import annotations

import html
import logging

import requests

from src.discovery import DiscoveredEvent

logger = logging.getLogger(__name__)


def format_event_message(event: DiscoveredEvent) -> str:
    """Format a discovered quiz/giveaway event as a Telegram HTML message."""
    title = html.escape(event.title)
    source = html.escape(event.source_name)
    url = html.escape(event.url)
    category = html.escape(event.category)

    lines = [
        f"🎯 <b>[{category}] 새 앱테크/경품 대상</b>",
        f"• <b>제목:</b> {title}",
        f"• <b>출처:</b> {source}",
    ]
    if event.deadline:
        lines.append(f"• <b>마감/일정:</b> {html.escape(event.deadline)}")
    if event.matched_keywords:
        kws = ", ".join(html.escape(k) for k in event.matched_keywords[:5])
        lines.append(f"• <b>키워드:</b> {kws}")
    if event.answer_hint:
        lines.append(f"• <b>정답/힌트:</b> <code>{html.escape(event.answer_hint)}</code>")
    if event.summary:
        lines.append(f"• <b>요약:</b> {html.escape(event.summary)}")
    lines.append(f"👉 <a href=\"{url}\">바로 응모/확인하기</a>")
    return "\n".join(lines)


def send_telegram_message(bot_token: str, chat_id: str, text: str) -> bool:
    """Send an HTML-formatted message via the Telegram Bot API."""
    if not bot_token or not chat_id or "your_telegram" in bot_token:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN 또는 TELEGRAM_CHAT_ID가 .env 파일에 올바르게 설정되지 않았습니다."
        )

    endpoint = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    resp = requests.post(endpoint, json=payload, timeout=15)
    if not resp.ok:
        logger.error("Telegram API error (%s): %s", resp.status_code, resp.text)
        resp.raise_for_status()
    return True
