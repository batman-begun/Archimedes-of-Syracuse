"""Local, idempotent fixture effect transport with durable JSON receipts."""

import hashlib
import json
import os
from pathlib import Path
import re


class FixtureToolError(Exception):
    pass


class FixtureTool:
    TOOL_NAME = "fixture.write_artifact"

    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()
        self.artifacts = self.root / "artifacts"
        self.receipts = self.root / "receipts"
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self.receipts.mkdir(parents=True, exist_ok=True)

    def _validate_intent_id(self, intent_id):
        if not re.fullmatch(r"[a-f0-9]{32}", intent_id):
            raise FixtureToolError("invalid fixture intent ID")

    def _receipt_path(self, intent_id):
        self._validate_intent_id(intent_id)
        return self.receipts / (intent_id + ".json")

    def _artifact_path(self, intent_id):
        self._validate_intent_id(intent_id)
        return self.artifacts / (intent_id + ".txt")

    def execute(self, intent_id, payload, crash_after=None):
        """Apply a confined effect once and persist a receipt independently."""
        receipt = self.read_receipt(intent_id)
        if receipt is not None:
            return receipt
        content = payload.get("text")
        if not isinstance(content, str) or not content:
            raise FixtureToolError("fixture artifact text must be non-empty")
        artifact_path = self._artifact_path(intent_id)
        if artifact_path.exists():
            raise FixtureToolError("artifact exists without receipt; outcome is uncertain")
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        with artifact_path.open("xb") as artifact_file:
            artifact_file.write(content.encode("utf-8"))
            artifact_file.flush()
            os.fsync(artifact_file.fileno())
        if crash_after == "effect":
            raise RuntimeError("synthetic crash after effect before receipt")
        receipt = {
            "intent_id": intent_id,
            "tool_name": self.TOOL_NAME,
            "artifact_relpath": str(artifact_path.relative_to(self.root)),
            "content_sha256": digest,
            "source_class": "SYNTHETIC_FIXTURE",
        }
        receipt_path = self._receipt_path(intent_id)
        temp_path = receipt_path.with_suffix(".tmp")
        with temp_path.open("w", encoding="utf-8") as receipt_file:
            json.dump(receipt, receipt_file, sort_keys=True)
            receipt_file.flush()
            os.fsync(receipt_file.fileno())
        os.replace(str(temp_path), str(receipt_path))
        if crash_after == "receipt":
            raise RuntimeError("synthetic crash after receipt before acknowledgement")
        return receipt

    def read_receipt(self, intent_id):
        path = self._receipt_path(intent_id)
        if not path.exists():
            return None
        with path.open("r", encoding="utf-8") as receipt_file:
            return json.load(receipt_file)

    def effect_count(self, run_id=None):
        # One artifact is written per dispatched intent. run_id is retained in
        # this interface so tests can query a run; intent IDs are run-derived.
        return len(list(self.artifacts.glob("*.txt")))
