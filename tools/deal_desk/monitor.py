from __future__ import annotations

import json
from typing import Any, Mapping


EVENT_FIELDS = (
    "event_id", "channel", "external_event_id", "thread_id", "actor_id", "in_reply_to",
    "body", "source_url", "kind", "correlation_status", "created_at", "evidence", "status",
)


def stable_monitor_payload(result: Mapping[str, Any]) -> str:
    """Stable prompt context for cron hash suppression; no per-run times or run IDs."""
    errors = sorted({str(item) for item in result.get("errors", [])})
    events = []
    for event in result.get("pending_events", []):
        events.append({key: event.get(key) for key in EVENT_FIELDS if key in event})
    events.sort(key=lambda event: str(event.get("event_id", "")))
    if errors:
        status = "source_error"
    elif events:
        status = "pending_events"
    else:
        status = "no_change"
    return json.dumps(
        {"errors": errors, "events": events, "status": status},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
