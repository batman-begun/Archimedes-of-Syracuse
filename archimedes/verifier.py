"""Independent verifier for synthetic fixture receipts."""

import hashlib
from pathlib import Path

from archimedes.tool import FixtureTool


class VerificationError(Exception):
    pass


class ReceiptVerifier:
    def __init__(self, fixture_root):
        self.root = Path(fixture_root).expanduser().resolve()

    def verify(self, intent, receipt):
        if not isinstance(receipt, dict):
            raise VerificationError("receipt is not an object")
        payload = intent["payload"]
        intent_id = intent["intent_id"]
        if receipt.get("intent_id") != intent_id:
            raise VerificationError("receipt intent does not match")
        if receipt.get("tool_name") != FixtureTool.TOOL_NAME:
            raise VerificationError("receipt tool is not allowed")
        if receipt.get("source_class") != "SYNTHETIC_FIXTURE":
            raise VerificationError("fixture receipt source is not synthetic")
        relpath = receipt.get("artifact_relpath")
        if relpath != "artifacts/%s.txt" % intent_id:
            raise VerificationError("receipt artifact path does not match intent")
        artifact = (self.root / relpath).resolve()
        if self.root not in artifact.parents:
            raise VerificationError("artifact escaped fixture root")
        try:
            content = artifact.read_bytes()
        except OSError as exc:
            raise VerificationError("artifact missing or unreadable") from exc
        expected = payload.get("text", "").encode("utf-8")
        digest = hashlib.sha256(content).hexdigest()
        if content != expected or digest != receipt.get("content_sha256"):
            raise VerificationError("artifact contents or digest do not match")
        return {"artifact_path": str(artifact), "content_sha256": digest}
