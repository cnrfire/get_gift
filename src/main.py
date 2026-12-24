"""CLI entrypoint for automatic quiz/event target discovery, web export, and Telegram alerts."""

from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

from src.config import AppConfig, load_config
from src.discovery import discover_targets
from src.exporter import export_events_json
from src.notifier import format_event_message, send_telegram_message
from src.storage import SeenStore, make_item_id

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


def run_cycle(
    config: AppConfig,
    dry_run: bool = False,
    no_telegram: bool = False,
    export_web: bool = True,
) -> int:
    """Run one discovery, optional Telegram notification, and web JSON export cycle."""
    store = SeenStore(config.db_path)
    events = discover_targets(config)
    new_count = 0

    for event in events:
        item_id = make_item_id(event.url, event.title)
        if store.is_seen(item_id):
            continue

        message = format_event_message(event)
        if dry_run:
            print("-" * 50)
            print(message)
            new_count += 1
            continue

        if not no_telegram:
            try:
                send_telegram_message(
                    config.telegram_bot_token,
                    config.telegram_chat_id,
                    message,
                )
                logger.info("Sent Telegram alert for: %s", event.title)
            except Exception as exc:
                logger.error("Failed to notify '%s': %s", event.title, exc)
                continue

        store.mark_seen(
            item_id,
            event.title,
            event.url,
            event.source_name,
            category=event.category,
            deadline=event.deadline,
            answer_hint=event.answer_hint,
        )
        new_count += 1

    if export_web and not dry_run:
        total = export_events_json(store, Path("docs/data/events.json"))
        logger.info("Exported %d events to docs/data/events.json", total)

    return new_count


def main() -> None:
    """Parse CLI arguments and run the notifier/exporter."""
    parser = argparse.ArgumentParser(
        description="앱테크/웹테크 퀴즈·경품 대상 자동 탐색, 웹 대시보드 내보내기 및 텔레그램 알림 봇"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="텔레그램 전송 및 DB/웹 저장 없이 탐색 결과만 콘솔에 출력",
    )
    parser.add_argument(
        "--no-telegram",
        action="store_true",
        help="텔레그램 전송 없이 DB 저장 및 웹 JSON(docs/data/events.json)만 업데이트",
    )
    parser.add_argument(
        "--export-only",
        action="store_true",
        help="새 크롤링 없이 현재 DB를 docs/data/events.json으로 내보내기",
    )
    parser.add_argument(
        "--loop",
        action="store_true",
        help="POLL_INTERVAL_SECONDS 주기로 계속 실행",
    )
    parser.add_argument(
        "--test-telegram",
        action="store_true",
        help=".env 설정으로 텔레그램 테스트 메시지 전송",
    )
    args = parser.parse_args()

    config = load_config()

    if args.test_telegram:
        send_telegram_message(
            config.telegram_bot_token,
            config.telegram_chat_id,
            "✅ <b>앱테크 자동 탐색 봇 연결 테스트 성공!</b>\n새로운 퀴즈/경품 이벤트가 발견되면 이 채팅으로 알려드립니다.",
        )
        print("텔레그램 테스트 메시지를 성공적으로 보냈습니다.")
        return

    if args.export_only:
        store = SeenStore(config.db_path)
        total = export_events_json(store, Path("docs/data/events.json"))
        print(f"Exported {total} events to docs/data/events.json")
        return

    if args.loop:
        logger.info("Starting continuous discovery loop (interval=%ss)", config.poll_interval_seconds)
        while True:
            count = run_cycle(config, dry_run=args.dry_run, no_telegram=args.no_telegram)
            logger.info("Cycle complete. New targets found: %d", count)
            time.sleep(config.poll_interval_seconds)
    else:
        count = run_cycle(config, dry_run=args.dry_run, no_telegram=args.no_telegram)
        logger.info("Single run complete. New targets found: %d", count)


if __name__ == "__main__":
    main()
