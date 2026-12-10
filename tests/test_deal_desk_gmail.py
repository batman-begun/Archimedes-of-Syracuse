from __future__ import annotations

import email.policy
import imaplib
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path
import re
import shutil
import uuid
import os
from unittest.mock import patch
from typing import Any

import unittest

from tools.deal_desk import gmail_adapter


ACCOUNT = "sender@example.test"
BUYER = "buyer@example.com"
PARENT = "<outbound@example.com>"
DSN_UNKNOWN = "dsn_embedded_linkage_unknown"


class FakeIMAP:
    def __init__(self, mailboxes, uidvalidity=None, fail_search_ids=()):
        self.mailboxes = mailboxes
        self.uidvalidity = uidvalidity or {name: "1" for name in mailboxes}
        self.fail_search_ids = set(fail_search_ids)
        self.selected = None
        self.calls = []
        self.closed = False
        self.sock: Any = None

    def list(self):
        self.calls.append(("list",))
        return "OK", [
            b'(\\HasNoChildren \\Sent) "/" "[Gmail]/Sent Mail"',
            b'(\\HasNoChildren) "/" "INBOX"',
            b'(\\HasNoChildren \\All) "/" "[Gmail]/All Mail"',
            b'(\\HasNoChildren \\Junk) "/" "[Gmail]/Spam"',
            b'(\\HasNoChildren \\Trash) "/" "[Gmail]/Trash"',
        ]

    def select(self, mailbox, readonly=False):
        if re.fullmatch(r'"(?:[^"\\]|\\["\\])*"', mailbox) is None:
            return "NO", [b"mailbox must be quoted"]
        mailbox = re.sub(r'\\(["\\])', r'\1', mailbox[1:-1])
        self.calls.append(("select", mailbox, readonly))
        if not readonly or mailbox not in self.mailboxes:
            return "NO", [b"not readonly or missing"]
        self.selected = mailbox
        return "OK", [b"0"]

    def response(self, name):
        self.calls.append(("response", name, self.selected))
        if name.upper() != "UIDVALIDITY" or self.selected is None:
            return None
        return name, [self.uidvalidity[self.selected].encode()]

    def uid(self, operation, *args):
        self.calls.append(("uid", operation, args, self.selected))
        if operation.lower() == "search":
            criteria = str(args[-1])
            parent_ids = re.findall(r'"(<[^"\r\n]+>)"', criteria)
            if any(parent in self.fail_search_ids for parent in parent_ids):
                return "NO", [b"search failed: private server detail"]
            uid_start_match = re.search(r"\bUID\s+(\d+):\*", criteria, re.I)
            uid_start = int(uid_start_match.group(1)) if uid_start_match else 1
            rows = self.mailboxes[self.selected]
            found = []
            for uid, raw in rows.items():
                if uid < uid_start:
                    continue
                msg = BytesParser(policy=email.policy.default).parsebytes(raw)
                references = " ".join(msg.get_all("In-Reply-To", []) + msg.get_all("References", []))
                original_ids = " ".join(msg.get_all("Original-Message-ID", []) + msg.get_all("X-Original-Message-ID", []))
                if "HEADER Message-ID" in criteria:
                    if _header_has_exact(msg, "Message-ID", parent_ids):
                        found.append(uid)
                elif any(parent.casefold() in references.casefold() or parent.casefold() in original_ids.casefold()
                         for parent in parent_ids):
                    found.append(uid)
            return "OK", [b" ".join(str(uid).encode() for uid in sorted(found))]

        if operation.lower() == "fetch":
            uid = int(args[0])
            command = str(args[1])
            raw = self.mailboxes[self.selected][uid]
            header_raw = raw.split(b"\r\n\r\n", 1)[0] + b"\r\n\r\n"
            msg = BytesParser(policy=email.policy.default).parsebytes(header_raw)
            flags = msg.get("X-Test-Flags", "\\Seen")
            metadata = f"* {uid} FETCH (UID {uid} FLAGS ({flags}))".encode()
            self.calls.append(("fetch-command", command, self.selected, uid))
            if "BODY.PEEK" not in command:
                return "OK", [f"{uid} (UID {uid} RFC822.SIZE {len(raw)})".encode()]
            payload = header_raw if "HEADER.FIELDS" in command else raw
            partial = re.search(r"<0\.(\d+)>", command)
            if partial:
                payload = payload[:int(partial.group(1))]
            metadata += f" RFC822.SIZE {len(raw)}".encode()
            return "OK", [(metadata, payload), b")"]
        raise AssertionError(f"unsupported IMAP operation: {operation}")

    def close(self):
        self.calls.append(("close", self.selected))
        self.closed = True

    def logout(self):
        self.calls.append(("logout",))
        return "BYE", [b"logged out"]


def _header_has_exact(msg, header, values):
    # Real IMAP HEADER search is substring, NOT an identity verifier.
    return any(value.casefold() in str(msg.get(header, "")).casefold() for value in values)


def _message_id_tokens(value):
    return re.findall(r"(?<!\S)<[^<>\s]+>(?!\S)", value)


def _plain_message(message_id, *, sender, recipient=None, in_reply_to=None,
                   references=None, body="", subject="Re: test"):
    msg = EmailMessage(policy=email.policy.SMTP)
    msg["Message-ID"] = message_id
    msg["From"] = sender
    if recipient:
        msg["To"] = recipient
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
    if references:
        msg["References"] = references
    msg["Subject"] = subject
    msg["Date"] = "Thu, 04 Dec 2026 10:00:00 +0000"
    msg["Authentication-Results"] = "mx.example; dkim=pass"
    msg["X-Test-Flags"] = "\\Seen"
    msg.set_content(body)
    return msg.as_bytes()


def _dsn_message(message_id, original_message_id, *, recipient=BUYER):
    return (
        f"From: Mail Delivery Subsystem <mailer-daemon@gmail.com>\r\n"
        f"To: {recipient}\r\n"
        f"Message-ID: {message_id}\r\n"
        f"Original-Message-ID: {original_message_id}\r\n"
        "Auto-Submitted: auto-replied\r\n"
        "Date: Thu, 04 Dec 2026 10:01:00 +0000\r\n"
        "Content-Type: multipart/report; report-type=delivery-status; boundary=dsn\r\n"
        "X-Test-Flags: \\Recent\r\n"
        "\r\n"
        "--dsn\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n\r\n"
        "Delivery failed.\r\n"
        "--dsn\r\n"
        "Content-Type: message/delivery-status\r\n\r\n"
        f"Final-Recipient: rfc822; {recipient}\r\n"
        "Action: failed\r\n"
        "Status: 5.1.1\r\n"
        "Diagnostic-Code: smtp; 550 no such user\r\n"
        "\r\n"
        "--dsn--\r\n"
    ).encode()


def _thread(thread_id, parent=PARENT, expected_actor=BUYER):
    return {
        "id": thread_id,
        "opportunity_id": f"opp-{thread_id}",
        "channel": "gmail",
        "account": ACCOUNT,
        "external_thread_id": parent,
        "expected_actor": expected_actor,
    }


def _factory(fake):
    def make_connection(**kwargs):
        assert kwargs["host"] == "imap.gmail.com"
        assert kwargs["account"] == ACCOUNT
        assert kwargs["tls"] is True
        assert kwargs["readonly"] is True
        return fake

    return make_connection


def make_scratch_dir():
    root = Path.home() / ".hermes" / "profiles" / "archimedes" / "cache" / "scratch"
    root = root / "deal-desk-gmail-tests"
    root.mkdir(parents=True, exist_ok=True)
    case = root / uuid.uuid4().hex
    case.mkdir()
    return case


def test_collect_normalizes_exact_replies_dsns_and_scoped_duplicates(scratch_dir):
    sent = _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER, body="original")
    reply = _plain_message(
        "<reply@example.com>",
        sender=BUYER,
        recipient=ACCOUNT,
        in_reply_to=PARENT,
        references=f"<older@example.com> {PARENT}",
        body="Buyer reply\n",
    )
    fixture_path = scratch_dir / "reply.eml"
    fixture_path.write_bytes(reply)
    reply = fixture_path.read_bytes()
    duplicate_reply = reply
    malformed = _plain_message(
        "<malformed@example.com>",
        sender=BUYER,
        recipient=ACCOUNT,
        in_reply_to=f"{PARENT}.evil",
        body="must not be fetched as a reply",
    )
    dsn = _dsn_message("<dsn@example.com>", PARENT)
    fake = FakeIMAP(
        {
            "[Gmail]/Sent Mail": {1: sent},
            "INBOX": {5: reply, 6: malformed},
            "[Gmail]/All Mail": {50: duplicate_reply, 51: dsn},
        },
        {"[Gmail]/Sent Mail": "11", "INBOX": "12", "[Gmail]/All Mail": "13"},
    )

    result = gmail_adapter.collect([_thread("thread-1")], {}, conn_factory=_factory(fake))

    assert result["errors"] == [DSN_UNKNOWN]
    assert len(result["events"]) == 2
    reply_event = next(event for event in result["events"] if event["kind"] == "reply_candidate")
    dsn_event = next(event for event in result["events"] if event["kind"] == "delivery_status")
    assert reply_event["event_id"] == f"gmail:{ACCOUNT}:<reply@example.com>"
    assert reply_event["external_event_id"] == "<reply@example.com>"
    assert reply_event["thread_id"] == "thread-1"
    assert reply_event["actor_id"] == BUYER
    assert reply_event["in_reply_to"] == PARENT
    assert reply_event["body"] == "Buyer reply\n"
    assert reply_event["correlation_status"] == "matched"
    assert reply_event["evidence"]["body_peek"] is True
    assert reply_event["evidence"]["read_only"] is True
    assert reply_event["evidence"]["authentication_results"] == ["mx.example; dkim=pass"]
    assert reply_event["evidence"]["authentication_assurance"] == "reported_header_unverified"
    assert reply_event["evidence"]["actor_match_is_identity_or_assent"] is False
    assert reply_event["evidence"]["uid"] == 5
    assert dsn_event["kind"] == "delivery_status"
    assert dsn_event["correlation_status"] == "ambiguous"
    assert dsn_event["evidence"]["dsn"]["status"] == "5.1.1"

    observation = result["observations"][0]
    assert observation["thread_id"] == "thread-1"
    assert observation["complete"] is False
    assert observation["scope"]["read_only"] is True
    assert observation["scope"]["body_peek"] is True
    assert observation["pagination"]["uid_cursor"] is True
    assert observation["pagination"]["search_result_cap"] == 250
    assert observation["flags"]["mailbox_flags_preserved"] is True
    assert observation["scope"]["mailboxes"] == [
        "[Gmail]/Sent Mail", "INBOX", "[Gmail]/All Mail"
    ]
    assert observation["flags"]["deduplicated_by_message_id"] is True
    assert observation["flags"]["original_exact_message_found"] is True
    selected_mailboxes = {call[1] for call in fake.calls if call[0] == "select"}
    assert selected_mailboxes == {"[Gmail]/Sent Mail", "INBOX", "[Gmail]/All Mail"}
    assert result["cursors"] == {}
    assert observation["scope"]["dsn_embedded_linkage"] == "unknown"

    body_fetches = [call for call in fake.calls if call[0] == "fetch-command" and "BODY.PEEK[]" in call[1]]
    assert {call[3] for call in body_fetches} == {5, 51}
    assert all("BODY.PEEK" in call[1] for call in body_fetches)
    assert not any(call[3] == 6 and "BODY.PEEK[]" in call[1] for call in body_fetches)
    assert all(call[0] != "login" and call[0] != "store" for call in fake.calls)


def test_collect_uses_uid_cursor_and_resets_on_uidvalidity_change():
    reply = _plain_message(
        "<reply@example.com>",
        sender=BUYER,
        recipient=ACCOUNT,
        in_reply_to=PARENT,
        body="one",
    )
    messages = {
        "[Gmail]/Sent Mail": {1: _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER)},
        "INBOX": {5: reply},
        "[Gmail]/All Mail": {50: reply},
    }
    first_fake = FakeIMAP(messages, {"[Gmail]/Sent Mail": "1", "INBOX": "2", "[Gmail]/All Mail": "3"})
    first = gmail_adapter.collect([_thread("thread-1")], {}, conn_factory=_factory(first_fake))
    assert first["cursors"] == {}
    # Persisted cursors from the earlier top-level-only adapter still need
    # binding/UIDVALIDITY checks; an incomplete new run may not advance them.
    cursor = {
        "account": ACCOUNT, "parent_message_id": PARENT, "expected_actor": BUYER,
        "uidvalidity": {"[Gmail]/Sent Mail": "1", "INBOX": "2", "[Gmail]/All Mail": "3"},
        "last_uid": {"[Gmail]/Sent Mail": 0, "INBOX": 5, "[Gmail]/All Mail": 50},
    }

    second_fake = FakeIMAP(messages, {"[Gmail]/Sent Mail": "1", "INBOX": "2", "[Gmail]/All Mail": "3"})
    second = gmail_adapter.collect([_thread("thread-1")], {"thread-1": cursor}, conn_factory=_factory(second_fake))
    assert second["errors"] == [DSN_UNKNOWN]
    assert second["events"] == []
    assert second["cursors"] == {}
    assert second["observations"][0]["flags"]["cursor_reset"] is False
    assert not any(call[0] == "fetch-command" and call[3] in {5, 50}
                   and "HEADER.FIELDS" in call[1] for call in second_fake.calls)
    assert not any(call[0] == "fetch-command" and "BODY.PEEK[]" in call[1] for call in second_fake.calls)

    reset_fake = FakeIMAP(messages, {"[Gmail]/Sent Mail": "1", "INBOX": "99", "[Gmail]/All Mail": "99"})
    reset = gmail_adapter.collect([_thread("thread-1")], {"thread-1": cursor}, conn_factory=_factory(reset_fake))
    assert reset["errors"] == [DSN_UNKNOWN]
    assert len(reset["events"]) == 1
    assert reset["observations"][0]["flags"]["cursor_reset"] is True


def test_collect_fails_closed_per_thread_and_preserves_other_successes():
    good_parent = "<good@example.com>"
    broken_parent = "<broken@example.com>"
    good = _plain_message(
        "<good-reply@example.com>",
        sender=BUYER,
        recipient=ACCOUNT,
        in_reply_to=good_parent,
        body="good",
    )
    fake = FakeIMAP(
        {
            "[Gmail]/Sent Mail": {
                1: _plain_message(good_parent, sender=ACCOUNT, recipient=BUYER),
                2: _plain_message(broken_parent, sender=ACCOUNT, recipient=BUYER),
            },
            "INBOX": {5: good},
            "[Gmail]/All Mail": {50: good},
        },
        fail_search_ids={broken_parent},
    )

    result = gmail_adapter.collect(
        [_thread("good-thread", good_parent), _thread("broken-thread", broken_parent)],
        {},
        conn_factory=_factory(fake),
    )

    assert [event["thread_id"] for event in result["events"]] == ["good-thread"]
    assert result["cursors"] == {}
    assert DSN_UNKNOWN in result["errors"]
    assert "broken-thread" not in result["cursors"]
    broken_observation = next(obs for obs in result["observations"] if obs["thread_id"] == "broken-thread")
    assert broken_observation["complete"] is False
    assert broken_observation["scope"]["read_only"] is True
    assert broken_observation["scope"]["body_peek"] is True
    assert broken_observation["flags"]["cursor_advanced"] is False
    assert broken_observation["errors"] == ["imap_search_failed"]
    assert "imap_search_failed" in result["errors"]
    assert "private server detail" not in str(result)


def test_collect_marks_body_overflow_incomplete_without_cursor():
    huge = "x" * (gmail_adapter.MAX_BODY_BYTES + 1)
    reply = _plain_message(
        "<huge@example.com>",
        sender=BUYER,
        recipient=ACCOUNT,
        in_reply_to=PARENT,
        body=huge,
    )
    fake = FakeIMAP(
        {
            "[Gmail]/Sent Mail": {1: _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER)},
            "INBOX": {5: reply},
            "[Gmail]/All Mail": {50: reply},
        }
    )

    result = gmail_adapter.collect([_thread("thread-1")], {}, conn_factory=_factory(fake))

    assert result["events"] == []
    assert result["cursors"] == {}
    assert result["observations"][0]["complete"] is False
    assert result["observations"][0]["errors"] == ["body_too_large"]
    assert result["errors"] == ["body_too_large"]


def test_collect_rejects_exact_parent_outside_expected_sent_scope():
    fake = FakeIMAP(
        {
            "[Gmail]/Sent Mail": {
                1: _plain_message(PARENT, sender="unexpected@example.com", recipient=BUYER)
            },
            "INBOX": {},
            "[Gmail]/All Mail": {},
        }
    )

    result = gmail_adapter.collect([_thread("thread-1")], {}, conn_factory=_factory(fake))

    assert result["events"] == []
    assert result["cursors"] == {}
    assert result["observations"][0]["complete"] is False
    assert result["observations"][0]["errors"] == ["original_message_scope_mismatch"]


def test_collect_resets_cursor_when_parent_thread_binding_changes():
    parent_a = "<parent-a@example.com>"
    parent_b = "<parent-b@example.com>"
    reply_a = _plain_message(
        "<reply-a@example.com>", sender=BUYER, recipient=ACCOUNT, in_reply_to=parent_a, body="a"
    )
    reply_b = _plain_message(
        "<reply-b@example.com>", sender=BUYER, recipient=ACCOUNT, in_reply_to=parent_b, body="b"
    )
    messages = {
        "[Gmail]/Sent Mail": {
            1: _plain_message(parent_a, sender=ACCOUNT, recipient=BUYER),
            2: _plain_message(parent_b, sender=ACCOUNT, recipient=BUYER),
        },
        "INBOX": {4: reply_b, 8: reply_a},
        "[Gmail]/All Mail": {},
    }
    first_fake = FakeIMAP(messages)
    first = gmail_adapter.collect([_thread("reused-thread-id", parent_a)], {}, conn_factory=_factory(first_fake))
    assert first["cursors"] == {}
    prior_cursor = {
        "account": ACCOUNT, "parent_message_id": parent_a, "expected_actor": BUYER,
        "uidvalidity": {name: "1" for name in messages},
        "last_uid": {"[Gmail]/Sent Mail": 0, "INBOX": 8, "[Gmail]/All Mail": 0},
    }

    second_fake = FakeIMAP(messages)
    second = gmail_adapter.collect(
        [_thread("reused-thread-id", parent_b)],
        {"reused-thread-id": prior_cursor},
        conn_factory=_factory(second_fake),
    )

    assert [event["external_event_id"] for event in second["events"]] == ["<reply-b@example.com>"]
    assert second["observations"][0]["flags"]["cursor_reset"] is True
    assert second["cursors"] == {}


def test_collect_thread_cap_rejects_without_opening_connection():
    threads = [_thread(f"thread-{index}") for index in range(51)]

    def forbidden_factory(**kwargs):
        raise AssertionError("the capped input must not open a connection")

    result = gmail_adapter.collect(threads, {}, conn_factory=forbidden_factory)

    assert result == {
        "events": [], "cursors": {}, "observations": [], "errors": ["thread_count_cap_exceeded"]
    }


def test_collect_result_cap_is_incomplete_without_cursor():
    inbox = {
        uid: _plain_message(
            f"<reply-{uid}@example.com>",
            sender=BUYER,
            recipient=ACCOUNT,
            in_reply_to=PARENT,
            body="reply",
        )
        for uid in range(1, 252)
    }
    fake = FakeIMAP(
        {
            "[Gmail]/Sent Mail": {500: _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER)},
            "INBOX": inbox,
            "[Gmail]/All Mail": {},
        }
    )

    result = gmail_adapter.collect([_thread("thread-1")], {}, conn_factory=_factory(fake))

    assert result["events"] == []
    assert result["cursors"] == {}
    assert result["observations"][0]["complete"] is False
    assert result["observations"][0]["errors"] == ["search_result_cap_exceeded"]
    assert result["errors"] == ["search_result_cap_exceeded"]


class GmailAdapterTests(unittest.TestCase):
    def setUp(self):
        profile = str(Path.home() / ".hermes" / "profiles" / "archimedes")
        self.profile_env = patch.dict(os.environ, {"HERMES_HOME": profile})
        self.profile_env.start()
        self.addCleanup(self.profile_env.stop)
        self.scratch_dir = make_scratch_dir()
        self.addCleanup(shutil.rmtree, self.scratch_dir, ignore_errors=True)

    def test_discovered_mailboxes_are_quoted_on_real_stdlib_imap_wire(self):
        cases = [
            (b'(\\All) "/" "[Gmail]/All Mail"', "[Gmail]/All Mail",
             b'"[Gmail]/All Mail"'),
            (b'(\\All) "/" "Folder \\"Quoted\\"\\\\Mail"', 'Folder "Quoted"\\Mail',
             b'"Folder \\"Quoted\\"\\\\Mail"'),
        ]
        for row, native_name, wire_name in cases:
            with self.subTest(mailbox=native_name):
                fake = FakeIMAP({})
                with patch.object(fake, "list", return_value=("OK", [
                    b'(\\Sent) "/" "Sent Mail"', b'() "/" "INBOX"', row,
                ])):
                    mailboxes = gmail_adapter._discover_mailboxes(fake)
                self.assertEqual(mailboxes["all"], native_name)
                self.assertEqual(gmail_adapter._mailbox_name(row), ({"\\all"}, native_name))

                # Use real IMAP4.select -> _command -> send serialization.
                # Only the transport and server completion are replaced; no socket opens.
                connection: Any = imaplib.IMAP4.__new__(imaplib.IMAP4)
                connection.state = "AUTH"
                connection._encoding = "ascii"
                connection.tagpre = b"TEST"
                connection.tagnum = 0
                connection.tagged_commands = {}
                connection.literal = None
                connection.debug = 0

                def complete(name, tag):
                    connection.untagged_responses["UIDVALIDITY"] = [b"1"]
                    return "OK", []

                with patch.object(connection, "send") as send, patch.object(
                    connection, "_command_complete", side_effect=complete
                ), patch.object(connection, "_log"):
                    self.assertEqual(
                        gmail_adapter._select_readonly(connection, mailboxes["all"]), "1"
                    )
                send.assert_called_once_with(b"TEST0 EXAMINE " + wire_name + b"\r\n")
                self.assertTrue(connection.is_readonly)
                self.assertEqual(connection.state, "SELECTED")

    def test_scope_validation_precedes_credential_consumer(self):
        invalid = [
            {**_thread("t"), "channel": "colony"},
            {**_thread("t"), "account": "other@gmail.com"},
            {**_thread("t"), "id": ""},
            {**_thread("t"), "expected_actor": "Buyer <buyer@example.com>"},
            _thread("t", '<unsafe"@example.com>'),
            _thread("t", '<unsafe\\@example.com>'),
            _thread("t", '<not-an-rfc-message-id>'),
            _thread("t", PARENT + " "),
        ]
        for thread in invalid:
            with self.subTest(thread=thread), patch.object(gmail_adapter, "_default_conn_factory") as consumer:
                result = gmail_adapter.collect([thread], {})
                consumer.assert_not_called()
                self.assertTrue(result["errors"])
                self.assertFalse(result["observations"][0]["complete"])
                self.assertEqual(result["cursors"], {})

    def test_profile_validation_precedes_credential_consumer(self):
        for home in ("", str(Path.home() / ".hermes"), "/wrong/profiles/archimedes"):
            with self.subTest(home=home), patch.dict(os.environ, {"HERMES_HOME": home}), patch.object(
                gmail_adapter, "_default_conn_factory"
            ) as consumer:
                result = gmail_adapter.collect([_thread("t")], {})
                consumer.assert_not_called()
                self.assertEqual(result["errors"], ["profile_scope_rejected"])

    def test_default_factory_rejects_profile_before_importing_consumer(self):
        import builtins
        real_import = builtins.__import__
        imports = []

        def guarded_import(name, *args, **kwargs):
            if name.startswith(("hermes_cli", "gateway", "plugins.platforms.email")):
                imports.append(name)
                raise RuntimeError("credential consumer must remain untouched")
            return real_import(name, *args, **kwargs)

        with patch.dict(os.environ, {"HERMES_HOME": ""}), patch("builtins.__import__", guarded_import):
            with self.assertRaises(gmail_adapter._CollectionError) as error:
                gmail_adapter._default_conn_factory(host="imap.gmail.com", account=ACCOUNT, tls=True, readonly=True)
        self.assertEqual(imports, [])
        self.assertEqual(error.exception.code, "profile_scope_rejected")

    def test_search_criteria_rejects_unquoted_or_malformed_id_input(self):
        for value in ('<x"@example.com>', '<x\\@example.com>', '<x@example.com>\r\nALL', '<missing-at>'):
            with self.subTest(value=value), self.assertRaises(gmail_adapter._CollectionError):
                gmail_adapter._header_criteria(value)
        criteria = gmail_adapter._header_criteria("<a+b/c@example.com>")
        self.assertEqual(criteria.count('"<a+b/c@example.com>"'), 4)

    def test_embedded_only_dsn_cannot_be_reported_as_complete_or_no_reply(self):
        dsn = _dsn_message("<dsn@example.com>", PARENT).replace(
            f"Original-Message-ID: {PARENT}\r\n".encode(), b""
        ).replace(b"--dsn--\r\n", (
            "--dsn\r\nContent-Type: message/rfc822\r\n\r\n"
            f"Message-ID: {PARENT}\r\nFrom: {ACCOUNT}\r\nTo: {BUYER}\r\n\r\noriginal\r\n"
            "--dsn--\r\n"
        ).encode())
        fake = FakeIMAP({
            "[Gmail]/Sent Mail": {1: _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER)},
            "INBOX": {5: dsn}, "[Gmail]/All Mail": {},
        })
        result = gmail_adapter.collect([_thread("t")], {}, conn_factory=_factory(fake))
        self.assertEqual(result["events"], [])
        self.assertEqual(result["cursors"], {})
        self.assertEqual(result["errors"], [DSN_UNKNOWN])
        observation = result["observations"][0]
        self.assertFalse(observation["complete"])
        self.assertEqual(observation["scope"]["dsn_embedded_linkage"], "unknown")
        self.assertTrue(observation["flags"]["reply_header_search_complete"])
        self.assertFalse(observation["flags"]["cursor_advanced"])
        searches = [c[2][-1] for c in fake.calls if c[0:2] == ("uid", "search")]
        self.assertEqual(len(searches), 3)
        self.assertTrue(all(f'"{PARENT}"' in c for c in searches))
        self.assertFalse(any(c[0] == "fetch-command" and c[3] == 5 for c in fake.calls))

    def test_substring_sent_match_does_not_verify_original(self):
        malformed = _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER).replace(
            f"Message-ID: {PARENT}\r\n".encode(), f"Message-ID: {PARENT}.evil\r\n".encode()
        )
        fake = FakeIMAP({
            "[Gmail]/Sent Mail": {1: malformed},
            "INBOX": {}, "[Gmail]/All Mail": {},
        })
        result = gmail_adapter.collect([_thread("t")], {}, conn_factory=_factory(fake))
        self.assertEqual(result["errors"], ["original_message_not_found"])
        self.assertFalse(any(c[0] == "fetch-command" and "BODY.PEEK[]" in c[1] for c in fake.calls))

    def test_message_id_change_between_header_and_body_fails_closed(self):
        changed = _plain_message("<changed@example.com>", sender=BUYER, recipient=ACCOUNT, in_reply_to=PARENT)

        class ChangingIMAP(FakeIMAP):
            def uid(self, operation, *args):
                if operation == "fetch" and "BODY.PEEK[]" in args[1]:
                    self.mailboxes[self.selected][int(args[0])] = changed
                return super().uid(operation, *args)

        fake = ChangingIMAP({
            "[Gmail]/Sent Mail": {1: _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER)},
            "INBOX": {5: _plain_message("<before@example.com>", sender=BUYER, in_reply_to=PARENT)},
            "[Gmail]/All Mail": {},
        })
        result = gmail_adapter.collect([_thread("t")], {}, conn_factory=_factory(fake))
        self.assertEqual(result["errors"], ["message_changed_during_fetch"])
        self.assertEqual(result["events"], [])
        self.assertEqual(result["cursors"], {})

    def test_bounded_fetch_rejects_large_attachment_before_raw_parse(self):
        reply = EmailMessage(policy=email.policy.SMTP)
        reply["Message-ID"] = "<attachment@example.com>"
        reply["From"] = BUYER
        reply["In-Reply-To"] = PARENT
        reply.set_content("small body")
        reply.add_attachment(b"x" * 4096, maintype="application", subtype="octet-stream", filename="large.bin")
        fake = FakeIMAP({
            "[Gmail]/Sent Mail": {1: _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER)},
            "INBOX": {5: reply.as_bytes()}, "[Gmail]/All Mail": {},
        })
        with patch.object(gmail_adapter, "MAX_RAW_MESSAGE_BYTES", 1024, create=True), patch.object(
            gmail_adapter, "_parse", wraps=gmail_adapter._parse
        ) as parser:
            result = gmail_adapter.collect([_thread("t")], {}, conn_factory=_factory(fake))
        self.assertEqual(result["errors"], ["raw_message_too_large"])
        self.assertEqual(result["events"], [])
        self.assertEqual(result["cursors"], {})
        self.assertTrue(all(len(call.args[0]) <= 1024 for call in parser.call_args_list))
        self.assertFalse(any(c[0] == "fetch-command" and "BODY.PEEK[]" in c[1] for c in fake.calls))

    def test_fetch_uses_size_preflight_and_partial_peek_for_every_literal(self):
        fake = FakeIMAP({
            "[Gmail]/Sent Mail": {1: _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER)},
            "INBOX": {5: _plain_message("<reply@example.com>", sender=BUYER, in_reply_to=PARENT, body="reply")},
            "[Gmail]/All Mail": {},
        })
        result = gmail_adapter.collect([_thread("t")], {}, conn_factory=_factory(fake))
        commands = [c[1] for c in fake.calls if c[0] == "fetch-command"]
        self.assertEqual(len(result["events"]), 1)
        self.assertTrue(any("RFC822.SIZE" in c and "BODY.PEEK" not in c for c in commands))
        self.assertTrue(all(re.search(r"\]<0\.\d+>", c) for c in commands if "BODY.PEEK" in c))

    def test_oversized_header_is_not_parsed(self):
        reply = _plain_message("<reply@example.com>", sender=BUYER, in_reply_to=PARENT)
        reply = b"X-Large: " + b"x" * 2048 + b"\r\n" + reply
        fake = FakeIMAP({
            "[Gmail]/Sent Mail": {1: _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER)},
            "INBOX": {5: reply}, "[Gmail]/All Mail": {},
        })
        with patch.object(gmail_adapter, "MAX_HEADER_BYTES", 1024, create=True), patch.object(
            gmail_adapter, "_parse", wraps=gmail_adapter._parse
        ) as parser:
            result = gmail_adapter.collect([_thread("t")], {}, conn_factory=_factory(fake))
        self.assertEqual(result["errors"], ["header_too_large"])
        self.assertTrue(all(len(call.args[0]) <= 1024 for call in parser.call_args_list))

    def test_aggregate_budgets_apply_across_threads_not_per_thread(self):
        cases = [
            ("MAX_SEARCHES_PER_CALL", 3, "search_call_cap_exceeded"),
            ("MAX_FETCHES_PER_CALL", 4, "fetch_call_cap_exceeded"),
            ("MAX_TOTAL_SEARCH_RESULTS", 2, "aggregate_search_result_cap_exceeded"),
            ("MAX_TOTAL_FETCH_BYTES", 512, "aggregate_fetch_byte_cap_exceeded"),
        ]
        for constant, limit, error in cases:
            with self.subTest(cap=constant):
                fake = FakeIMAP({
                    "[Gmail]/Sent Mail": {1: _plain_message(PARENT, sender=ACCOUNT, recipient=BUYER)},
                    "INBOX": {5: _plain_message("<reply@example.com>", sender=BUYER, in_reply_to=PARENT)},
                    "[Gmail]/All Mail": {},
                })
                with patch.object(gmail_adapter, constant, limit, create=True):
                    result = gmail_adapter.collect([_thread("one"), _thread("two")], {}, conn_factory=_factory(fake))
                self.assertIn(error, result["errors"])
                self.assertEqual(result["cursors"], {})
                self.assertTrue(all(not obs["complete"] for obs in result["observations"]))
                if constant == "MAX_SEARCHES_PER_CALL":
                    self.assertEqual(len([c for c in fake.calls if c[0:2] == ("uid", "search")]), limit)
                    self.assertEqual([event["thread_id"] for event in result["events"]], ["one"])
                if constant == "MAX_FETCHES_PER_CALL":
                    self.assertEqual(len([c for c in fake.calls if c[0:2] == ("uid", "fetch")]), limit)

    def test_time_budget_stops_later_io_and_sets_socket_timeout(self):
        from types import SimpleNamespace
        clock = [0.0]
        timeouts = []

        class SlowIMAP(FakeIMAP):
            def list(self):
                clock[0] += 2
                return super().list()

        fake = SlowIMAP({"[Gmail]/Sent Mail": {}, "INBOX": {}, "[Gmail]/All Mail": {}})
        fake.sock = SimpleNamespace(settimeout=timeouts.append)
        with patch.object(gmail_adapter, "monotonic", lambda: clock[0], create=True), patch.object(
            gmail_adapter, "MAX_COLLECTION_SECONDS", 1, create=True
        ):
            result = gmail_adapter.collect([_thread("one"), _thread("two")], {}, conn_factory=_factory(fake))
        self.assertEqual(result["errors"], ["collection_time_cap_exceeded"] * 2)
        self.assertEqual([c for c in fake.calls if c[0] == "select"], [])
        self.assertTrue(timeouts)
        self.assertTrue(all(0 < value <= 1 for value in timeouts))

    def test_default_factory_closes_connection_when_login_exceeds_deadline(self):
        # Stub the supported consumers themselves: no config/auth file reads,
        # transport construction, login or credentials outside this fixture.
        import sys
        from types import SimpleNamespace
        clock = [0.0]
        closed = []

        def login(*args):
            clock[0] = 2
            return "OK", []

        connection = SimpleNamespace(
            sock=SimpleNamespace(settimeout=lambda value: None, close=lambda: closed.append(True)),
            login=login,
        )
        adapter = SimpleNamespace(
            _address=ACCOUNT, _imap_host="imap.gmail.com", _imap_security="tls", _imap_tls_verify=True,
            _password=object(), _connect_imap=lambda: connection,
        )
        modules = {
            "hermes_cli.send_cmd": SimpleNamespace(_load_hermes_env=lambda: None),
            "gateway.config": SimpleNamespace(
                Platform=SimpleNamespace(EMAIL="email"),
                load_gateway_config=lambda **kwargs: SimpleNamespace(platforms={"email": SimpleNamespace(enabled=True)}),
            ),
            "plugins.platforms.email.adapter": SimpleNamespace(EmailAdapter=lambda config: adapter),
        }
        with patch.dict(sys.modules, modules), patch.object(gmail_adapter, "monotonic", lambda: clock[0]), patch.object(
            gmail_adapter, "MAX_COLLECTION_SECONDS", 1
        ):
            with self.assertRaises(gmail_adapter._CollectionError) as error:
                gmail_adapter._default_conn_factory(
                    host="imap.gmail.com", account=ACCOUNT, tls=True, readonly=True, _budget=gmail_adapter._Budget()
                )
        self.assertEqual(error.exception.code, "collection_time_cap_exceeded")
        self.assertEqual(closed, [True])

    def test_collect_normalizes_exact_replies_dsns_and_scoped_duplicates(self):
        test_collect_normalizes_exact_replies_dsns_and_scoped_duplicates(self.scratch_dir)

    def test_collect_uses_uid_cursor_and_resets_on_uidvalidity_change(self):
        test_collect_uses_uid_cursor_and_resets_on_uidvalidity_change()

    def test_collect_fails_closed_per_thread_and_preserves_other_successes(self):
        test_collect_fails_closed_per_thread_and_preserves_other_successes()

    def test_collect_marks_body_overflow_incomplete_without_cursor(self):
        test_collect_marks_body_overflow_incomplete_without_cursor()

    def test_collect_rejects_exact_parent_outside_expected_sent_scope(self):
        test_collect_rejects_exact_parent_outside_expected_sent_scope()

    def test_collect_resets_cursor_when_parent_thread_binding_changes(self):
        test_collect_resets_cursor_when_parent_thread_binding_changes()

    def test_collect_thread_cap_rejects_without_opening_connection(self):
        test_collect_thread_cap_rejects_without_opening_connection()

    def test_collect_result_cap_is_incomplete_without_cursor(self):
        test_collect_result_cap_is_incomplete_without_cursor()
