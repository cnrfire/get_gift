"""Export discovered events to JSON for the static web dashboard."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.storage import SeenStore


def export_events_json(
    store: SeenStore,
    output_path: Path = Path("docs/data/events.json"),
    max_items: int = 500,
) -> int:
    """Merge existing web JSON with DB events and write sorted output."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    merged: dict[str, dict[str, Any]] = {}
    if output_path.exists():
        try:
            existing = json.loads(output_path.read_text(encoding="utf-8"))
            for item in existing.get("events", []):
                if isinstance(item, dict) and item.get("id"):
                    merged[item["id"]] = item
        except (json.JSONDecodeError, OSError):
            pass

    for row in store.list_events(limit=max_items):
        merged[row["id"]] = row

    sorted_events = sorted(
        merged.values(),
        key=lambda x: x.get("discovered_at", ""),
        reverse=True,
    )[:max_items]

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(sorted_events),
        "events": sorted_events,
    }
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return len(sorted_events)
