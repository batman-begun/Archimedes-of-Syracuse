"""Offline source-health regressions; never load real config or credentials."""
from __future__ import annotations

import builtins
from contextlib import contextmanager
import copy
from email.message import Message
import imaplib
import io
import json
import os
from pathlib import Path
import socket
import ssl
from types import SimpleNamespace
import unittest
import urllib.error
from unittest.mock import patch

from tools.deal_desk import gmail_adapter as gmail
from tools.deal_desk import colony_adapter as colony


PRIVATE = "fixture-private-password-server-body"


def gmail_thread(thread_id="gmail-fixture"):
    return {
        "id": thread_id, "channel": "gmail", "account": gmail.ACCOUNT,
        "external_thread_id": "<fixture@example.com>", "expected_actor": "buyer@example.com",
    }


POST = "00000000-0000-4000-8000-11e594f48195"
ANCHOR = "00000000-0000-4000-8000-e79acd97ac88"


def colony_thread(thread_id="colony-fixture"):
    return {
        "id": thread_id, "channel": "colony", "account": colony.COLONY_ACCOUNT,
        "external_thread_id": POST, "anchor_id": ANCHOR, "expected_actor": None,
    }


@contextmanager
def supported_email_fixture(*, failure=None, error: Exception | None = None):
    """Replace only the supported consumer seam, not collection/error handling."""
    calls = []

    def step(name, result=None):
        def run(*args, **kwargs):
            calls.append(name)
            if failure == name:
                assert error is not None
                raise error
            return result
        return run

    connection = SimpleNamespace(
        sock=SimpleNamespace(settimeout=step("timeout"), close=step("close")),
        login=step("login", ("OK", [])), logout=step("logout"),
    )
    adapter = SimpleNamespace(
        _address=gmail.ACCOUNT, _imap_host=gmail.IMAP_HOST,
        _imap_security="tls", _imap_tls_verify=True, _password=object(),
        _connect_imap=step("connect", connection),
    )
    consumers = {
        "hermes_cli.send_cmd": SimpleNamespace(_load_hermes_env=step("load_environment")),
        "gateway.config": SimpleNamespace(
            Platform=SimpleNamespace(EMAIL="email"),
            load_gateway_config=step("load_configuration", SimpleNamespace(
                platforms={"email": SimpleNamespace(enabled=True)},
            )),
        ),
        "plugins.platforms.email.adapter": SimpleNamespace(EmailAdapter=step("initialize_adapter", adapter)),
    }
    real_import = builtins.__import__

    def import_consumer(name, *args, **kwargs):
        if name in consumers:
            calls.append("import:" + name)
            if failure == "import:" + name:
                assert error is not None
                raise error
            return consumers[name]
        return real_import(name, *args, **kwargs)

    with patch("builtins.__import__", import_consumer):
        yield calls, adapter, connection


class GmailSourceHealthTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {
            "HERMES_HOME": str(Path.home() / ".hermes" / "profiles" / "archimedes"),
        })
        env.start()
        self.addCleanup(env.stop)

    def assert_unknown(self, result, prior):
        self.assertEqual(result["events"], [])
        self.assertEqual(result["cursors"], {})
        self.assertEqual(prior, {"gmail-fixture": {"last_uid": {"INBOX": 7}}})
        self.assertFalse(result["observations"][0]["complete"])
        self.assertFalse(result["observations"][0]["flags"]["cursor_advanced"])
        self.assertNotIn(PRIVATE, json.dumps(result))

    def test_import_failure_has_stable_phase_and_class_in_persistable_evidence(self):
        prior = {"gmail-fixture": {"last_uid": {"INBOX": 7}}}
        with supported_email_fixture(
            failure="import:gateway.config", error=ModuleNotFoundError(PRIVATE),
        ) as (calls, _, __):
            result = gmail.collect([gmail_thread()], copy.deepcopy(prior))
        self.assertEqual(result["errors"], ["imap_connect_failed"])
        self.assert_unknown(result, prior)
        self.assertEqual(result["observations"][0].get("evidence", {}).get("source_health"), {
            "phase": "import_gateway_config", "error_class": "import_error",
        })
        self.assertNotIn("connect", calls)
        self.assertNotIn("login", calls)

    def test_config_and_connection_failures_are_distinct_without_exception_text(self):
        cases = [
            ("import:hermes_cli.send_cmd", ImportError(PRIVATE), "import_environment_loader", "import_error"),
            ("import:plugins.platforms.email.adapter", PermissionError(PRIVATE), "import_email_adapter", "permission_error"),
            ("load_environment", FileNotFoundError(PRIVATE), "load_environment", "file_not_found"),
            ("load_configuration", ValueError(PRIVATE), "load_configuration", "invalid_value"),
            ("initialize_adapter", TypeError(PRIVATE), "initialize_adapter", "invalid_type"),
            ("connect", socket.gaierror(-2, PRIVATE), "connect", "dns_error"),
            ("connect", ssl.SSLCertVerificationError(PRIVATE), "connect", "tls_verification_error"),
            ("connect", ssl.SSLError(PRIVATE), "connect", "tls_error"),
            ("connect", TimeoutError(PRIVATE), "connect", "timeout"),
            ("connect", ConnectionRefusedError(PRIVATE), "connect", "connection_error"),
            ("connect", OSError(PRIVATE), "connect", "os_error"),
            ("connect", RuntimeError(PRIVATE), "connect", "unexpected_error"),
            ("login", imaplib.IMAP4.abort(PRIVATE), "login", "imap_abort"),
            # imaplib.error also covers transient NOs: never label it bad credentials.
            ("login", imaplib.IMAP4.error(PRIVATE), "login", "imap_protocol_error"),
        ]
        for failure, error, phase, error_class in cases:
            with self.subTest(failure=failure, error_class=error_class), supported_email_fixture(
                failure=failure, error=error,
            ) as (calls, _, __):
                prior = {"gmail-fixture": {"last_uid": {"INBOX": 7}}}
                result = gmail.collect([gmail_thread()], prior)
                self.assert_unknown(result, prior)
                self.assertEqual(result["observations"][0].get("evidence", {}).get("source_health"), {
                    "phase": phase, "error_class": error_class,
                })
                self.assertLessEqual(calls.count("connect"), 1)
                self.assertLessEqual(calls.count("login"), 1)
                self.assertEqual(calls.count("close"), int(failure == "login"))

    def test_known_configuration_and_login_rejections_have_health_codes(self):
        cases = [
            ("disabled", "imap_not_configured", "validate_configuration", "configuration_missing"),
            ("scope", "imap_scope_rejected", "validate_adapter_scope", "policy_rejected"),
            ("login", "imap_login_failed", "login", "server_rejected"),
        ]
        for failure, code, phase, error_class in cases:
            with self.subTest(failure=failure), supported_email_fixture() as (calls, adapter, connection):
                if failure == "disabled":
                    original_import = builtins.__import__

                    def disabled(name, *args, **kwargs):
                        module = original_import(name, *args, **kwargs)
                        if name == "gateway.config":
                            module.load_gateway_config = lambda **kwargs: SimpleNamespace(platforms={})
                        return module
                    extra_patch = patch("builtins.__import__", disabled)
                elif failure == "scope":
                    adapter._address = "unapproved@example.com"
                    extra_patch = patch.object(connection, "login", wraps=connection.login)
                else:
                    extra_patch = patch.object(connection, "login", return_value=("NO", [PRIVATE]))
                with extra_patch:
                    result = gmail.collect([gmail_thread()], {})
                self.assertEqual(result["errors"], [code])
                self.assertEqual(result["observations"][0].get("evidence", {}).get("source_health"), {
                    "phase": phase, "error_class": error_class,
                })
                self.assertEqual(result["cursors"], {})
                self.assertNotIn(PRIVATE, json.dumps(result))
                self.assertEqual(calls.count("connect"), int(failure == "login"))

    def test_injected_factory_failure_is_unknown_for_each_thread_without_cursor_mutation(self):
        prior = {"gmail-fixture": {"last_uid": {"INBOX": 7}}}
        snapshot = copy.deepcopy(prior)
        calls = []

        def factory(**kwargs):
            calls.append(kwargs)
            raise TimeoutError(PRIVATE)

        result = gmail.collect([gmail_thread(), gmail_thread("second")], prior, conn_factory=factory)
        self.assertEqual(prior, snapshot)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result["cursors"], {})
        self.assertEqual(result["events"], [])
        self.assertEqual(len(result["observations"]), 2)
        for observation in result["observations"]:
            self.assertFalse(observation["complete"])
            self.assertEqual(observation.get("evidence", {}).get("source_health"), {
                "phase": "connect", "error_class": "timeout",
            })
        self.assertNotIn(PRIVATE, json.dumps(result))


    def test_profile_rejection_has_health_before_consumer_import(self):
        with patch.dict(os.environ, {"HERMES_HOME": ""}), supported_email_fixture() as (calls, _, __):
            result = gmail.collect([gmail_thread()], {})
        self.assertEqual(result["errors"], ["profile_scope_rejected"])
        self.assertEqual(calls, [])
        self.assertEqual(result["observations"][0].get("evidence", {}).get("source_health"), {
            "phase": "validate_profile", "error_class": "policy_rejected",
        })

    def test_imap_command_failure_retains_operation_phase(self):
        class FailedIMAP:
            def __init__(self):
                self.logouts = 0

            def list(self):
                raise TimeoutError(PRIVATE)

            def logout(self):
                self.logouts += 1

        connection = FailedIMAP()
        result = gmail.collect([gmail_thread()], {}, conn_factory=lambda **kwargs: connection)
        self.assertEqual(result["errors"], ["imap_list_failed"])
        self.assertEqual(result["observations"][0].get("evidence", {}).get("source_health"), {
            "phase": "list", "error_class": "timeout",
        })
        self.assertEqual(result["cursors"], {})
        self.assertFalse(result["observations"][0]["complete"])
        self.assertEqual(connection.logouts, 1)
        self.assertNotIn(PRIVATE, json.dumps(result))


class ColonySourceHealthTests(unittest.TestCase):
    def test_http_open_failure_records_sanitized_phase_and_class(self):
        opener = SimpleNamespace(open=lambda *args, **kwargs: self.fail("unpatched open"))
        cases = [
            (socket.gaierror(-2, PRIVATE), "dns_error"),
            (ssl.SSLCertVerificationError(PRIVATE), "tls_verification_error"),
            (ssl.SSLError(PRIVATE), "tls_error"),
            (TimeoutError(PRIVATE), "timeout"),
            (ConnectionRefusedError(PRIVATE), "connection_error"),
            (PermissionError(PRIVATE), "permission_error"),
            (OSError(PRIVATE), "os_error"),
            (RuntimeError(PRIVATE), "unexpected_error"),
            (urllib.error.URLError(PRIVATE), "url_error"),
        ]
        for underlying, error_class in cases:
            # urllib wraps typed transport causes in URLError.reason.
            error = underlying if isinstance(underlying, urllib.error.URLError) else urllib.error.URLError(underlying)
            with self.subTest(error_class=error_class), patch.object(
                colony.urllib.request, "build_opener", return_value=opener,
            ), patch.object(opener, "open", side_effect=error) as opened:
                prior = {"colony-fixture": {"post_id": POST, "anchor_id": ANCHOR, "seen_event_ids": []}}
                snapshot = copy.deepcopy(prior)
                result = colony.collect([colony_thread()], prior)
                self.assertEqual(result["errors"], ["COLONY_FETCH_ERROR"])
                self.assertEqual(result["events"], [])
                self.assertEqual(result["cursors"], {})
                self.assertEqual(prior, snapshot)
                self.assertFalse(result["observations"][0]["complete"])
                self.assertEqual(result["observations"][0].get("evidence", {}).get("source_health"), {
                    "phase": "http_open", "error_class": error_class,
                })
                self.assertNotIn(PRIVATE, json.dumps(result))
                opened.assert_called_once()

    def test_http_error_reports_only_numeric_status_and_closes_response(self):
        response = io.BytesIO(PRIVATE.encode())
        error = urllib.error.HTTPError("https://private.invalid/" + PRIVATE, 503, PRIVATE, Message(), response)
        opener = SimpleNamespace(open=lambda *args, **kwargs: self.fail("unpatched open"))
        try:
            with patch.object(colony.urllib.request, "build_opener", return_value=opener), patch.object(
                opener, "open", side_effect=error,
            ) as opened:
                result = colony.collect([colony_thread()], {})
            self.assertEqual(result["observations"][0].get("evidence", {}).get("source_health"), {
                "phase": "http_open", "error_class": "http_error", "http_status": 503,
            })
            self.assertTrue(response.closed)
            self.assertNotIn(PRIVATE, json.dumps(result))
            self.assertEqual(result["cursors"], {})
            opened.assert_called_once()
        finally:
            error.close()


    def test_injected_context_and_detail_failures_have_distinct_phases(self):
        reply_id = "00000000-0000-4000-8000-993224b4fe85"
        context = {"comments": [
            {"id": ANCHOR, "parent_id": None}, {"id": reply_id, "parent_id": ANCHOR},
        ], "comment_count": 2, "comments_truncated": False}
        for phase in ("context_fetch", "detail_fetch"):
            calls = []

            def fetch(url):
                calls.append(url)
                if phase == "detail_fetch" and "/context?" in url:
                    return context
                raise TimeoutError(PRIVATE)

            with self.subTest(phase=phase):
                result = colony.collect([colony_thread()], {}, fetch_json=fetch)
                self.assertEqual(result["errors"], ["COLONY_FETCH_ERROR"])
                self.assertEqual(result["observations"][0].get("evidence", {}).get("source_health"), {
                    "phase": phase, "error_class": "timeout",
                })
                self.assertEqual(result["cursors"], {})
                self.assertEqual(result["events"], [])
                self.assertFalse(result["observations"][0]["complete"])
                self.assertEqual(len(calls), 1 if phase == "context_fetch" else 2)
                self.assertNotIn(PRIVATE, json.dumps(result))

    def test_invalid_json_records_decode_phase_without_response_body(self):
        closed = []

        class Response:
            def __init__(self):
                self.chunks = [PRIVATE.encode(), b""]

            def __enter__(self):
                return self

            def __exit__(self, *args):
                closed.append(True)

            def geturl(self):
                return colony.ORIGIN

            def read1(self, size):
                return self.chunks.pop(0)

        opener = SimpleNamespace(open=lambda *args, **kwargs: Response())
        with patch.object(colony.urllib.request, "build_opener", return_value=opener):
            result = colony.collect([colony_thread()], {})
        self.assertEqual(result["errors"], ["COLONY_INVALID_JSON"])
        self.assertEqual(result["observations"][0].get("evidence", {}).get("source_health"), {
            "phase": "decode_json", "error_class": "invalid_json",
        })
        self.assertEqual(closed, [True])
        self.assertEqual(result["cursors"], {})
        self.assertNotIn(PRIVATE, json.dumps(result))

    def test_http_body_read_failure_retains_phase_and_closes_response(self):
        closed = []

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                closed.append(True)

            def geturl(self):
                return colony.ORIGIN

            def read1(self, size):
                raise TimeoutError(PRIVATE)

        opener = SimpleNamespace(open=lambda *args, **kwargs: Response())
        with patch.object(colony.urllib.request, "build_opener", return_value=opener):
            result = colony.collect([colony_thread()], {})
        self.assertEqual(result["observations"][0].get("evidence", {}).get("source_health"), {
            "phase": "http_read", "error_class": "timeout",
        })
        self.assertEqual(closed, [True])
        self.assertEqual(result["cursors"], {})
        self.assertNotIn(PRIVATE, json.dumps(result))


if __name__ == "__main__":
    unittest.main()
