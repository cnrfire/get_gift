"""Event category classification and deadline date extraction."""

from __future__ import annotations

import re
from datetime import date

CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("퀴즈", ("퀴즈", "정답", "ox", "초성", "쏠퀴즈", "스타퀴즈", "돈버는퀴즈", "행운퀴즈")),
    ("설문", ("설문", "투표", "만족도", "리서치", "의견조사")),
    ("선착순", ("선착순", "한정", "소진시", "소진 시", "조기마감")),
    (
        "가입/혜택",
        (
            "가입",
            "신규",
            "최초접속",
            "쿠폰",
            "할인",
            "적립",
            "캐시백",
            "출석",
            "룰렛",
            "페이백",
            "채널추가",
            "카카오채널",
            "원 받으세요",
            "원+",
        ),
    ),
    (
        "추첨",
        (
            "추첨",
            "응모",
            "당첨",
            "이벤트",
            "경품",
            "구독",
            "팔로우",
            "댓글",
            "소문내기",
            "모집",
            "체험단",
        ),
    ),
]

_ISO_DATE_RE = re.compile(r"(20\d{2})[-./](\d{1,2})[-./](\d{1,2})")
_SHORT_YEAR_DATE_RE = re.compile(r"(?:^|\D)(\d{2})\.(\d{1,2})\.(\d{1,2})(?:\D|$)")
_TILDE_MD_RE = re.compile(r"~\s*(\d{1,2})\s*[/.]\s*(\d{1,2})")
_KOREAN_MD_RE = re.compile(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일")


def classify_event(title: str, summary: str = "") -> str:
    """Classify an event into 퀴즈, 설문, 선착순, 추첨, or 가입/혜택."""
    text = f"{title} {summary}".lower()
    for category, keywords in CATEGORY_RULES:
        if any(kw in text for kw in keywords):
            return category
    return "추첨"


def _safe_date(year: int, month: int, day: int) -> str:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return ""


def extract_deadline(text: str, reference_date: date | None = None) -> str:
    """Extract a deadline or event date as YYYY-MM-DD if present in text."""
    ref = reference_date or date.today()

    m = _ISO_DATE_RE.search(text)
    if m:
        return _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    m = _SHORT_YEAR_DATE_RE.search(text)
    if m:
        return _safe_date(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))

    m = _TILDE_MD_RE.search(text)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        year = ref.year + (1 if month < ref.month and (ref.month - month) >= 6 else 0)
        return _safe_date(year, month, day)

    m = _KOREAN_MD_RE.search(text)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
        year = ref.year + (1 if month < ref.month and (ref.month - month) >= 6 else 0)
        return _safe_date(year, month, day)

    return ""
