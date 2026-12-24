"""Unit tests for config, discovery, storage, and Telegram formatting."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from src.classifier import classify_event, extract_deadline
from src.config import AppConfig, SourceConfig, load_config
from src.discovery import DiscoveredEvent, discover_targets, extract_answer_hint
from src.exporter import export_events_json
from src.notifier import format_event_message, send_telegram_message
from src.storage import SeenStore, make_item_id


def test_extract_answer_hint_regex() -> None:
    text = "오늘의 캐시워크 돈버는퀴즈 정답은 '삼성페이' 입니다. 많은 참여 바랍니다."
    assert extract_answer_hint(text) == "삼성페이"


def test_seen_store_deduplication(tmp_path: Path) -> None:
    db_path = tmp_path / "test_state.db"
    store = SeenStore(db_path)
    item_id = make_item_id("https://example.com/quiz/1", "퀴즈1")

    assert not store.is_seen(item_id)
    store.mark_seen(item_id, "퀴즈1", "https://example.com/quiz/1", "테스트소스")
    assert store.is_seen(item_id)


def test_format_event_message_escapes_html() -> None:
    event = DiscoveredEvent(
        title="오늘의 <퀴즈> 이벤트",
        url="https://example.com/event?a=1&b=2",
        source_name="테스트",
        matched_keywords=["퀴즈"],
        answer_hint="정답123",
    )
    msg = format_event_message(event)
    assert "&lt;퀴즈&gt;" in msg
    assert "정답123" in msg
    assert "https://example.com/event?a=1&amp;b=2" in msg


def test_discover_targets_rss_mock() -> None:
    rss_xml = """<?xml version="1.0" encoding="UTF-8" ?>
    <rss version="2.0">
      <channel>
        <title>Test Feed</title>
        <item>
          <title>New Quiz Event! 정답: 사과</title>
          <link>https://example.com/quiz-apple</link>
          <description>퀴즈 맞추고 기프티콘 받기</description>
        </item>
        <item>
          <title>Unrelated News</title>
          <link>https://example.com/news</link>
          <description>Nothing here</description>
        </item>
      </channel>
    </rss>""".encode("utf-8")

    mock_resp = MagicMock()
    mock_resp.content = rss_xml
    mock_resp.raise_for_status = MagicMock()

    cfg = AppConfig(
        keywords=["퀴즈", "기프티콘"],
        sources=[SourceConfig(name="MockRSS", type="rss", url="https://example.com/rss")],
    )

    with patch("src.discovery.requests.get", return_value=mock_resp):
        events = discover_targets(cfg)

    assert len(events) == 1
    assert events[0].url == "https://example.com/quiz-apple"
    assert events[0].answer_hint == "사과"


def test_send_telegram_message_mock() -> None:
    mock_resp = MagicMock()
    mock_resp.ok = True

    with patch("src.notifier.requests.post", return_value=mock_resp) as post_mock:
        ok = send_telegram_message("123:ABC", "99999", "hello")

    assert ok is True
    post_mock.assert_called_once()


def test_load_config_reads_env_and_sources(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("TELEGRAM_BOT_TOKEN=tok123\nTELEGRAM_CHAT_ID=chat456\n", encoding="utf-8")

    sources_file = tmp_path / "sources.yaml"
    sources_file.write_text(
        "sources:\n  - name: S1\n    type: rss\n    url: https://example.com/rss\n",
        encoding="utf-8",
    )

    cfg = load_config(env_path=env_file, sources_path=sources_file)
    assert cfg.telegram_bot_token == "tok123"
    assert cfg.telegram_chat_id == "chat456"
    assert len(cfg.sources) == 1


def test_classify_event_categories() -> None:
    assert classify_event("신한 쏠퀴즈 오늘의 정답") == "퀴즈"
    assert classify_event("SNS 만족도 조사 설문 이벤트") == "설문"
    assert classify_event("선착순 100명 커피 증정") == "선착순"
    assert classify_event("모니모 신규 가입 고객 5000원 지급") == "가입/혜택"
    assert classify_event("유튜브 구독 및 댓글 추첨 이벤트") == "추첨"


def test_extract_deadline_formats() -> None:
    from datetime import date

    ref = date(2026, 12, 24)
    assert extract_deadline("만족도 조사 이벤트 ~ 12/27", reference_date=ref) == "2026-12-27"
    assert extract_deadline("내년 1월 29일까지 이벤트", reference_date=ref) == "2027-01-29"
    assert extract_deadline("[27.01.19] AI 세미나", reference_date=ref) == "2027-01-19"


def test_export_events_json(tmp_path: Path) -> None:
    db_path = tmp_path / "state.db"
    store = SeenStore(db_path)
    store.mark_seen("id1", "퀴즈1", "https://example.com/1", "소스1", category="퀴즈", deadline="2026-12-25")

    out = tmp_path / "docs" / "data" / "events.json"
    total = export_events_json(store, output_path=out)
    assert total == 1
    assert out.exists()
    content = out.read_text(encoding="utf-8")
    assert "퀴즈1" in content
    assert "2026-12-25" in content
