from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable, Mapping
from copy import deepcopy
from typing import Any

from .channels import Adapter, ChannelAdapter, ChannelRegistry, failed_collection, normalize_collection
from .store import DealDeskStore


Wake = Callable[[dict[str, Any]], Any]


def _fingerprint(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class DealDeskDispatcher:
    """One bounded read-only collection pass across all configured channels."""

    def __init__(self, store: DealDeskStore, adapters: Mapping[str, Adapter | ChannelAdapter]):
        self.store = store
        self.adapters = dict(adapters)

    def run(self, *, run_id: str | None = None, wake: Wake | None = None,
            guard: Callable[[], bool] | None = None,
            apply_collection: Callable[[Mapping[str, Any]], None] | None = None) -> dict[str, Any]:
        def require_active() -> None:
            if guard is not None and not guard():
                raise RuntimeError("deal_desk_control_inactive")
        require_active()
        run_id = run_id or f"deal-desk-{uuid.uuid4().hex}"
        self.store.start_dispatch(run_id)
        all_events: list[dict[str, Any]] = []
        all_errors: list[str] = []
        observations: list[dict[str, Any]] = []
        source_results: list[dict[str, Any]] = []
        try:
            threads = self.store.list_threads(eligible_only=True)
            registry = ChannelRegistry(self.adapters)
            for channel, channel_threads in registry.batches(threads):
                require_active()
                adapter = registry.get(channel)
                if adapter is None:
                    result = failed_collection(channel, channel_threads,
                                               f"adapter_missing:{channel}", attempted=False)
                else:
                    cursors = {thread["id"]: thread["cursor"] for thread in channel_threads}
                    try:
                        result = adapter.collect(deepcopy(channel_threads), deepcopy(cursors))
                    except Exception:
                        result = failed_collection(channel, channel_threads, f"adapter_failed:{channel}")
                result = normalize_collection(channel, channel_threads, result)
                require_active()
                (apply_collection or self.store.apply_collection)(result)
                all_events.extend(result["events"])
                observations.extend(result["observations"])
                all_errors.extend(str(error) for error in result["errors"])
                source_results.append({
                    "channel": channel,
                    "event_count": len(result["events"]),
                    "observation_count": len(result["observations"]),
                    "error_count": len(result["errors"]),
                })

            new_ids = {str(event["event_id"]) for event in all_events}
            pending = self.store.pending_events()
            pending_ids = {event["event_id"] for event in pending}
            payload = {
                "run_id": run_id,
                "events": [event for event in pending if event["event_id"] in new_ids],
                "pending_events": pending,
                "observations": observations,
                "errors": all_errors,
                "source_results": source_results,
            }
            fingerprint = _fingerprint({
                "pending": [event["event_id"] for event in pending],
                "errors": all_errors,
            })
            if all_errors:
                status = "source_error"
                model_wake = "not_requested"
            elif not pending_ids:
                status = "no_change"
                model_wake = "not_requested"
            elif wake is None:
                status = "new_events_pending"
                model_wake = "not_requested"
            else:
                require_active()
                decision = wake(payload)
                if decision is True:
                    acknowledgements = pending_ids
                elif isinstance(decision, (list, tuple, set, frozenset)):
                    acknowledgements = {str(item) for item in decision}
                else:
                    acknowledgements = set()
                for event_id in acknowledgements:
                    if event_id in pending_ids:
                        require_active()
                        self.store.ack_event(event_id, run_id)
                status = (
                    "woke_and_acknowledged"
                    if acknowledgements >= pending_ids
                    else "wake_unacknowledged"
                )
                model_wake = "requested"
            self.store.finish_dispatch(
                run_id, status, fingerprint=fingerprint,
                source_errors=all_errors, model_wake=model_wake,
                metadata={"new_event_ids": sorted(new_ids), "source_results": source_results},
            )
            return {
                "run_id": run_id,
                "status": status,
                "fingerprint": fingerprint,
                "events": all_events,
                "pending_events": self.store.pending_events(),
                "observations": observations,
                "errors": all_errors,
                "model_wake": model_wake,
            }
        except Exception:
            self.store.finish_dispatch(
                run_id, "failed", source_errors=["dispatcher_failed"],
                model_wake="not_requested",
            )
            raise
