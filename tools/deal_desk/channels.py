"""Injected READ collectors only; registration is not platform access or authority.

No discovery, dynamic imports, credentials, network or outbound transport lives
here. Callers supply trusted code implementing the existing collect(threads,
cursors) contract. Source-specific scope/identity/I/O budgets remain in each
adapter; the dispatcher still owns storage, lifecycle guards and model wakes.
"""
from __future__ import annotations

import json
from collections import Counter, deque
from collections.abc import Callable, Iterator, Mapping
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import islice
from typing import Any


Adapter = Callable[[list[dict[str, Any]], dict[str, dict[str, Any] | None]], dict[str, Any]]
# Conservative common batch bound: Colony currently accepts 16, Gmail 50.
# This bounds threads per call, not total pass duration or network/model costs.
MAX_THREADS_PER_BATCH = 16


def failed_collection(channel: str, threads: list[dict[str, Any]], code: str,
                      *, attempted: bool = True) -> dict[str, Any]:
    """Unknown, never a healthy empty collection; retain exact local coverage."""
    stamp = datetime.now(timezone.utc).isoformat()
    return {'events': [], 'cursors': {}, 'errors': [code], 'observations': [
        {'thread_id': thread['id'], 'checked_at': stamp, 'complete': False,
         'scope': {'channel': channel}, 'errors': [code],
         'evidence': {'collection_attempted': attempted, 'normalized_failure': True}}
        for thread in threads
    ]}


def normalize_collection(channel: str, threads: list[dict[str, Any]],
                         result: Any) -> dict[str, Any]:
    """Require exactly one attributable observation for every requested thread.

    A bad batch commits only synthetic UNKNOWN observations, never its events or
    cursors. Other batches/channels remain independently collectable.
    """
    invalid = f'adapter_scope_invalid:{channel}'
    allowed = {thread['id'] for thread in threads}
    if (not isinstance(result, dict)
            or not isinstance(result.get('events'), list)
            or not isinstance(result.get('cursors'), dict)
            or not isinstance(result.get('observations'), list)
            or not isinstance(result.get('errors'), list)):
        return failed_collection(channel, threads, invalid)
    try:
        # Match durable JSON/UTF-8 storage before any commit. Reject arbitrary
        # objects, cycles, non-finite values and invalid Unicode, not stringify.
        json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False).encode('utf-8')
        result = deepcopy(result)
    except (TypeError, ValueError, OverflowError, RecursionError):
        return failed_collection(channel, threads, invalid)
    if any(not isinstance(code, str) or not code for code in result['errors']):
        return failed_collection(channel, threads, invalid)
    observations = result['observations']
    ids = [o.get('thread_id') for o in observations if isinstance(o, dict)]
    if (len(ids) != len(observations) or any(not isinstance(i, str) for i in ids)
            or len(ids) != len(set(ids)) or set(ids) != allowed
            or not set(result['cursors']) <= allowed
            or any(not isinstance(cursor, dict) for cursor in result['cursors'].values())):
        return failed_collection(channel, threads, invalid)
    for observation in observations:
        if (type(observation.get('complete')) is not bool
                or not isinstance(observation.get('checked_at'), str)
                or not observation['checked_at']
                or not isinstance(observation.get('scope', {}), dict)
                or not isinstance(observation.get('evidence', {}), dict)
                or not isinstance(observation.get('errors', []), list)
                or any(not isinstance(code, str) or not code for code in observation.get('errors', []))
                or observation.get('channel', channel) != channel):
            return failed_collection(channel, threads, invalid)
    event_ids: set[str] = set()
    for event in result['events']:
        if (not isinstance(event, dict)
                or any(not isinstance(event.get(key), str) or not event[key]
                       for key in ('event_id', 'channel', 'external_event_id', 'thread_id',
                                   'kind', 'correlation_status', 'observed_at'))
                or event['thread_id'] not in allowed or event['channel'] != channel
                or event['event_id'] in event_ids
                or any(event.get(key) is not None and not isinstance(event[key], str)
                       for key in ('actor_id', 'in_reply_to', 'created_at'))
                or (event.get('source_url') is not None and not isinstance(event['source_url'], str))
                or not isinstance(event.get('evidence', {}), dict)
                or not isinstance(event.get('body', ''), str)
                or len(event.get('body', '').encode('utf-8')) > 32 * 1024):
            return failed_collection(channel, threads, invalid)
        event_ids.add(event['event_id'])
    observation_errors: list[str] = []
    for observation in observations:
        errors = observation.setdefault('errors', [])
        if not observation['complete'] or errors:
            observation['complete'] = False
            if not errors:
                errors.append(f'source_incomplete:{channel}')
            result['cursors'].pop(observation['thread_id'], None)
        observation_errors.extend(errors)
    # Preserve source error multiplicity for downstream attribution. Supplement
    # only occurrences missing from the top-level list; do not double-count.
    result['errors'].extend((Counter(observation_errors) - Counter(result['errors'])).elements())
    return result


@dataclass(frozen=True)
class ChannelAdapter:
    collect: Adapter
    batch_size: int = MAX_THREADS_PER_BATCH

    def __post_init__(self) -> None:
        if (not callable(self.collect) or type(self.batch_size) is not int
                or not 1 <= self.batch_size <= MAX_THREADS_PER_BATCH):
            raise ValueError('invalid_read_adapter')

    @property
    def capabilities(self) -> frozenset[str]:
        # Deliberately no outbound capability, even if the callable has send().
        return frozenset({'read'})


class ChannelRegistry(Mapping[str, ChannelAdapter]):
    """Explicit caller-owned registry; plain callables retain v1 compatibility."""

    def __init__(self, adapters: Mapping[str, Adapter | ChannelAdapter]):
        if any(not isinstance(channel, str) or not channel for channel in adapters):
            raise ValueError('invalid_channel')
        self._adapters = {
            channel: adapter if isinstance(adapter, ChannelAdapter) else ChannelAdapter(adapter)
            for channel, adapter in adapters.items()
        }

    def __getitem__(self, channel: str) -> ChannelAdapter:
        return self._adapters[channel]

    def __iter__(self) -> Iterator[str]:
        return iter(self._adapters)

    def __len__(self) -> int:
        return len(self._adapters)

    def capabilities(self, channel: str) -> frozenset[str]:
        adapter = self._adapters.get(channel)
        return adapter.capabilities if adapter is not None else frozenset()

    def batches(self, threads: list[dict[str, Any]]) -> Iterator[tuple[str, list[dict[str, Any]]]]:
        """Visit every eligible thread, round-robin across bounded channel batches.

        No fixed first-five selection or truncation. A blocking injected adapter
        cannot be preempted here; existing runtime/adapter deadlines still apply.
        """
        grouped: dict[str, list[dict[str, Any]]] = {}
        for thread in threads:
            grouped.setdefault(thread['channel'], []).append(thread)
        pending = deque((channel, iter(grouped[channel])) for channel in sorted(grouped))
        while pending:
            channel, iterator = pending.popleft()
            adapter = self._adapters.get(channel)
            size = adapter.batch_size if adapter is not None else MAX_THREADS_PER_BATCH
            batch = list(islice(iterator, size))
            if batch:
                yield channel, batch
                pending.append((channel, iterator))
