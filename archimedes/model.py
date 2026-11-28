"""Deterministic structured-response test doubles; no network or tools."""

import copy
import time


class ModelUnavailable(Exception):
    """The local model fixture is configured to simulate unavailability."""


class ModelDouble:
    def __init__(self, overrides=None, on_respond=None, available=True, delay=0.0):
        self.overrides = overrides or {}
        self.on_respond = on_respond
        self.available = available
        self.delay = delay
        self.call_count = 0

    def respond(self, event_id, kind):
        if not self.available:
            raise ModelUnavailable("synthetic model unavailable")
        self.call_count += 1
        if self.delay:
            time.sleep(self.delay)
        if self.on_respond is not None:
            self.on_respond(event_id, kind)
        if event_id in self.overrides:
            return copy.deepcopy(self.overrides[event_id])
        if kind == "obligation":
            return {
                "kind": "obligation",
                "artifact_text": "Synthetic obligation artifact for %s\n" % event_id,
            }
        if kind == "opportunity":
            return {
                "kind": "opportunity",
                "title": "Synthetic unmet local need",
                "source_ref": "synthetic://market/need-001",
                "need": "A fictional local service has an unserved scheduling gap.",
                "estimated_cost_cents": 1200,
                "test_hypothesis": "A fictional, consent-based pilot could test demand.",
            }
        if kind == "own_time":
            return {
                "kind": "own_time",
                "abstain": False,
                "topic": "A synthetic question about ancient geometry",
                "note": "Explore one question without requiring an artifact.",
            }
        raise ValueError("unknown event kind: %s" % kind)
