from __future__ import annotations

import json
import unittest
import urllib.request
from unittest.mock import patch

from tools.deal_desk import colony_adapter as adapter

from tools.deal_desk.colony_adapter import BODY_CAP, collect


POST = "00000000-0000-4000-8000-b0e04d6cded0"
ANCHOR = "00000000-0000-4000-8000-158ddd37d250"
BUYER = "00000000-0000-4000-8000-bd7662a5eeb4"
OTHER = "00000000-0000-4000-8000-b454f82c5857"
OWN = "00000000-0000-4000-8000-e208c8ddf8bd"
B1 = "00000000-0000-4000-8000-f6222a1106ee"
B2 = "00000000-0000-4000-8000-f1d11edf5c5c"


def thread(thread_id="t-1", post=POST, anchor=ANCHOR, expected: str | None=BUYER):
    return {
        "id": thread_id,
        "opportunity_id": "opp-1",
        "channel": "colony",
        "account": "example-agent",
        "external_thread_id": post,
        "anchor_id": anchor,
        "expected_actor": expected,
        "anchor_created_at": "2026-12-04T00:00:00Z",
    }


def comment(comment_id, *, parent_id=None, actor_id=None, body="reply", created_at="2026-12-04T00:01:00Z"):
    author = {"display_name": "Buyer-looking display name"}
    if actor_id is not None:
        author["id"] = actor_id
    return {
        "id": comment_id,
        "parent_id": parent_id,
        "author": author,
        "body": body,
        "safe_text": body,
        "created_at": created_at,
    }


def page(comments, count, truncated: object=False, **extra):
    result = {
        "comments": comments,
        "comment_count": count,
        "comments_truncated": truncated,
    }
    result.update(extra)
    return result


def detail(comment_id, post_id, parent_id, actor_id, username, body="reply"):
    return {
        "id": comment_id,
        "post_id": post_id,
        "parent_id": parent_id,
        "author": {"id": actor_id, "username": username},
        "body": body,
        "safe_text": body,
        "created_at": "2026-12-04T00:01:00Z",
    }


class ColonyCollectTests(unittest.TestCase):
    def test_redirects_are_rejected_without_extra_transport_requests(self):
        request = urllib.request.Request("https://thecolony.cc/api/v1/posts/test")
        for target in ("https://thecolony.cc/elsewhere", "https://other.example/path"):
            with self.subTest(target=target), self.assertRaisesRegex(
                adapter._AdapterError, "COLONY_REDIRECT_REJECTED"
            ):
                adapter._SameOriginRedirectHandler().redirect_request(
                    request, None, 302, "Found", {}, target
                )

    def test_default_transport_checks_deadline_between_body_chunks(self):
        clock = [0.0]
        requests = []
        reads = []
        payload = json.dumps(page([comment(ANCHOR, actor_id=OWN)], 1)).encode("utf-8")

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def geturl(self):
                return requests[-1].full_url

            def read(self, size):
                raise AssertionError("Use bounded single-read chunks")

            def read1(self, size):
                reads.append(size)
                clock[0] += 1
                return payload[:min(8, size)]

        class Opener:
            def open(self, request, timeout):
                requests.append(request)
                self_timeout = timeout
                if self_timeout > 2:
                    raise AssertionError("timeout exceeds remaining call budget")
                return Response()

        with patch.object(adapter, "MAX_TOTAL_SECONDS", 2), patch(
            "time.monotonic", side_effect=lambda: clock[0]
        ), patch.object(adapter.urllib.request, "build_opener", return_value=Opener()):
            result = collect([thread("first"), thread("second")], {})
        self.assertEqual(len(requests), 1)
        self.assertEqual(len(reads), 2)
        self.assertEqual(requests[0].get_method(), "GET")
        self.assertFalse(requests[0].has_header("Authorization"))
        self.assertIn("COLONY_TIME_LIMIT", result["errors"])
        self.assertEqual(result["cursors"], {})

    def test_seen_uuid_revisions_surface_evidence_without_advancing_cursor(self):
        original = comment(B1, parent_id=ANCHOR, actor_id=BUYER, body="original")
        for change in ("body", "actor", "edited_at", "legacy_cursor"):
            with self.subTest(change=change):
                first = collect([thread()], {}, fetch_json=lambda url: page([
                    comment(ANCHOR, actor_id=OWN), original,
                ], 2))
                revised = dict(original)
                if change == "body":
                    revised.update(body="revised", safe_text="revised")
                elif change == "actor":
                    revised["author"] = {"id": OTHER}
                elif change == "edited_at":
                    revised["edited_at"] = "2026-12-04T01:00:00Z"
                else:
                    first["cursors"]["t-1"].pop("event_fingerprints", None)
                result = collect([thread()], first["cursors"], fetch_json=lambda url: page([
                    comment(ANCHOR, actor_id=OWN), revised,
                ], 2))
                self.assertFalse(result["observations"][0]["complete"])
                self.assertNotIn("t-1", result["cursors"])
                self.assertEqual(result["events"], [])
                evidence = result["observations"][0]["flags"]["revised_events"][0]
                # The frozen store persists observation.evidence, not flags.
                self.assertEqual(
                    result["observations"][0].get("evidence", {}).get("revised_events"),
                    [evidence],
                )
                self.assertEqual(evidence["event_id"], first["events"][0]["event_id"])
                self.assertEqual(evidence["body"], revised["safe_text"])
                self.assertIn("COLONY_EVENT_REVISION_UNRESOLVED", result["errors"])

    def test_seen_descendant_disappearance_cannot_claim_complete(self):
        first = collect([thread()], {}, fetch_json=lambda url: page([
            comment(ANCHOR, actor_id=OWN), comment(B1, parent_id=ANCHOR, actor_id=BUYER),
        ], 2))
        result = collect([thread()], first["cursors"], fetch_json=lambda url: page([
            comment(ANCHOR, actor_id=OWN),
        ], 1))
        self.assertFalse(result["observations"][0]["complete"])
        self.assertEqual(result["cursors"], {})
        self.assertIn("COLONY_SEEN_EVENT_MISSING", result["errors"])

    def test_missing_parent_id_is_not_an_explicit_null_root(self):
        anchor = comment(ANCHOR, actor_id=OWN)
        buyer_reply = comment(B1, parent_id=ANCHOR, actor_id=BUYER)
        del buyer_reply["parent_id"]
        payload = page([anchor, buyer_reply], 2, False)

        result = collect([thread()], {}, fetch_json=lambda url: payload)

        self.assertFalse(result["observations"][0]["complete"])
        self.assertEqual(result["cursors"], {})
        self.assertEqual(result["events"], [])
        self.assertEqual(result["errors"], ["COLONY_MALFORMED_RESPONSE"])

        # Explicit null is known ancestry: an unrelated root, not a descendant.
        buyer_reply["parent_id"] = None
        root_result = collect([thread()], {}, fetch_json=lambda url: payload)
        self.assertTrue(root_result["observations"][0]["complete"])
        self.assertEqual(root_result["errors"], [])
        self.assertEqual(root_result["events"], [])
        self.assertEqual(root_result["cursors"]["t-1"]["seen_event_ids"], [])
        self.assertEqual(root_result["cursors"]["t-1"]["covered_comments"], 2)

    def test_malformed_pagination_deleted_anchor_and_missing_parent_fail_closed(self):
        anchor = comment(ANCHOR, actor_id=OWN)
        deleted = dict(anchor, deleted=True)
        variants = [
            page([anchor], True), page([anchor], 1, "false"),
            page([], 2, True), page([anchor], 0), page([anchor], 1, True),
            page([deleted], 1),
            page([anchor, comment(B1, parent_id=B2, actor_id=BUYER)], 2),
        ]
        for payload in variants:
            with self.subTest(payload=payload):
                result = collect([thread()], {}, fetch_json=lambda url: payload)
                self.assertFalse(result["observations"][0]["complete"])
                self.assertEqual(result["cursors"], {})
                self.assertEqual(result["events"], [])
                self.assertTrue(result["errors"])

    def test_collect_enforces_aggregate_resource_envelope(self):
        payload = page([comment(ANCHOR, actor_id=OWN)], 1)
        tracked = [thread(f"t-{index}") for index in range(3)]
        cases = [
            ("MAX_THREADS", 2, "COLONY_THREAD_LIMIT", 0),
            ("MAX_REQUESTS", 1, "COLONY_REQUEST_LIMIT", 1),
            ("MAX_TOTAL_BYTES", len(json.dumps(payload).encode("utf-8")) + 1,
             "COLONY_BYTE_LIMIT", 2),
            ("MAX_TOTAL_SECONDS", 2, "COLONY_TIME_LIMIT", 1),
        ]
        for constant, cap, error, expected_calls in cases:
            with self.subTest(resource=constant):
                calls = []
                clock = [0.0]

                def fetch(url):
                    calls.append(url)
                    if constant == "MAX_TOTAL_SECONDS":
                        clock[0] += 3
                    return payload

                with patch.object(adapter, constant, cap, create=True), patch(
                    "time.monotonic", side_effect=lambda: clock[0]
                ):
                    result = collect(tracked, {}, fetch_json=fetch)
                self.assertEqual(len(calls), expected_calls)
                self.assertIn(error, result["errors"])
                self.assertFalse(result["observations"][-1]["complete"])
                self.assertNotIn("t-2", result["cursors"])
                if constant == "MAX_THREADS":
                    self.assertEqual(
                        [item["thread_id"] for item in result["observations"]],
                        [item["id"] for item in tracked],
                    )
                if constant in ("MAX_REQUESTS", "MAX_TOTAL_BYTES"):
                    self.assertIn("t-0", result["cursors"])

    def test_detail_requests_share_the_call_request_limit(self):
        calls = []

        def fetch(url):
            calls.append(url)
            if "/comments/" in url:
                return detail(B1, POST, ANCHOR, BUYER, "buyer")
            return page([comment(ANCHOR, actor_id=OWN),
                         comment(B1, parent_id=ANCHOR)], 2)

        with patch.object(adapter, "MAX_REQUESTS", 2, create=True):
            result = collect([thread("first"), thread("second")], {}, fetch_json=fetch)
        self.assertEqual(len(calls), 2)
        self.assertIn("first", result["cursors"])
        self.assertNotIn("second", result["cursors"])
        self.assertIn("COLONY_REQUEST_LIMIT", result["errors"])

    def test_unknown_expected_actor_emits_ambiguous_anchored_reply(self):
        result = collect(
            [thread(expected=None)], {},
            fetch_json=lambda url: page([
                comment(ANCHOR, actor_id=OWN),
                comment(B1, parent_id=ANCHOR, actor_id=BUYER),
            ], 2),
        )
        self.assertEqual(len(result["events"]), 1)
        self.assertEqual(result["events"][0]["correlation_status"], "ambiguous")
        self.assertFalse(result["events"][0]["evidence"]["actor_match"])
        self.assertTrue(result["observations"][0]["complete"])
        self.assertEqual(result["errors"], [])

    def test_resolves_actor_uuid_from_public_comment_detail(self):
        anchor = comment(ANCHOR, actor_id=OWN, body="own anchor")
        anchor["author"] = "example-agent"
        anchor["author_username"] = "example-agent"
        buyer_reply = comment(B1, parent_id=ANCHOR, actor_id=BUYER, body="reply")
        buyer_reply["author"] = "pirx-market-research"
        buyer_reply["author_username"] = "pirx-market-research"
        context_url = f"https://thecolony.cc/api/v1/posts/{POST}/context?limit=100&offset=0"
        detail_url = f"https://thecolony.cc/api/v1/comments/{B1}"
        responses = {
            context_url: page([anchor, buyer_reply], 2, False),
            detail_url: detail(B1, POST, ANCHOR, BUYER, "pirx-market-research", "verified body"),
        }

        result = collect([thread()], {}, fetch_json=lambda url: responses[url])

        self.assertEqual(len(result["events"]), 1)
        self.assertEqual(result["events"][0]["actor_id"], BUYER)
        self.assertEqual(result["events"][0]["body"], "verified body")
        self.assertEqual(result["events"][0]["correlation_status"], "matched")

    def test_collects_paginated_descendants_from_exact_post_context(self):
        anchor = comment(ANCHOR, actor_id=OWN, body="own anchor")
        direct = comment(B1, parent_id=ANCHOR, actor_id=BUYER, body="first buyer reply")
        descendant = comment(B2, parent_id=B1, actor_id=BUYER, body="safe plain reply")
        unrelated = [
            comment(
                f"77777777-7777-4777-8777-{index:012x}",
                actor_id=OTHER,
                body="unrelated root",
            )
            for index in range(1, 99)
        ]
        first_page = [anchor, direct, *unrelated]
        responses = {
            f"https://thecolony.cc/api/v1/posts/{POST}/context?limit=100&offset=0": page(
                first_page, 101, True
            ),
            f"https://thecolony.cc/api/v1/posts/{POST}/context?limit=100&offset=100": page(
                [descendant], 101, False
            ),
        }
        calls = []

        def fetch_json(url):
            calls.append(url)
            return responses[url]

        result = collect([thread()], {}, fetch_json=fetch_json)

        self.assertEqual(calls, list(responses))
        self.assertEqual([event["external_event_id"] for event in result["events"]], [B1, B2])
        self.assertEqual(result["events"][0]["correlation_status"], "matched")
        self.assertEqual(result["events"][1]["in_reply_to"], B1)
        self.assertEqual(result["events"][1]["body"], "safe plain reply")
        self.assertTrue(result["observations"][0]["complete"])
        self.assertEqual(result["errors"], [])
        cursor = result["cursors"]["t-1"]
        self.assertEqual(cursor["seen_event_ids"], sorted([B1, B2]))
        self.assertEqual(cursor["comment_count"], 101)
        self.assertEqual(cursor["covered_comments"], 101)
        self.assertTrue(all(url.startswith("https://thecolony.cc/") for url in calls))

    def test_complete_observation_has_scope_and_pagination_flags(self):
        result = collect(
            [thread()],
            {},
            fetch_json=lambda url: page([comment(ANCHOR, actor_id=OWN)], 1, False),
        )

        observation = result["observations"][0]
        self.assertTrue(observation["complete"])
        self.assertEqual(observation["scope"]["post_id"], POST)
        self.assertTrue(observation["flags"]["pagination_complete"])
        self.assertEqual(observation["flags"]["covered_comments"], 1)

    def test_cursor_cannot_be_reused_for_another_post_or_anchor(self):
        other_post = "00000000-0000-4000-8000-a9703d75e616"
        prior_cursor = {
            "t-1": {
                "post_id": other_post,
                "anchor_id": ANCHOR,
                "seen_event_ids": [],
            }
        }
        result = collect(
            [thread()],
            prior_cursor,
            fetch_json=lambda url: page([comment(ANCHOR, actor_id=OWN)], 1, False),
        )

        self.assertEqual(result["events"], [])
        self.assertNotIn("t-1", result["cursors"])
        self.assertIn("COLONY_CURSOR_SCOPE_MISMATCH", result["errors"])

    def test_cursor_deduplicates_prior_uuids_and_is_stable(self):
        responses = {
            f"https://thecolony.cc/api/v1/posts/{POST}/context?limit=100&offset=0": page(
                [
                    comment(ANCHOR, actor_id=OWN),
                    comment(B1, parent_id=ANCHOR, actor_id=BUYER),
                ],
                2,
                False,
            )
        }
        fetch_json = lambda url: responses[url]
        first = collect([thread()], {}, fetch_json=fetch_json)
        second = collect([thread()], first["cursors"], fetch_json=fetch_json)

        self.assertEqual(len(first["events"]), 1)
        self.assertEqual(second["events"], [])
        self.assertEqual(second["cursors"], first["cursors"])
        self.assertTrue(second["observations"][0]["complete"])

    def test_display_name_does_not_match_expected_actor(self):
        wrong_actor = comment(
            B1,
            parent_id=ANCHOR,
            actor_id=OTHER,
            body="looks like the buyer by display name",
        )
        result = collect(
            [thread()],
            {},
            fetch_json=lambda url: page(
                [comment(ANCHOR, actor_id=OWN), wrong_actor], 2, False
            ),
        )

        self.assertEqual(len(result["events"]), 1)
        self.assertEqual(result["events"][0]["actor_id"], OTHER)
        self.assertEqual(result["events"][0]["correlation_status"], "ambiguous")

    def test_missing_actor_id_fails_closed_without_cursor(self):
        missing_actor = comment(B1, parent_id=ANCHOR, actor_id=None)
        missing_detail_actor = detail(B1, POST, ANCHOR, None, "buyer-looking-name")

        def fetch_json(url):
            if "/context?" in url:
                return page([comment(ANCHOR, actor_id=OWN), missing_actor], 2, False)
            return missing_detail_actor

        result = collect([thread()], {}, fetch_json=fetch_json)

        self.assertEqual(result["events"], [])
        self.assertNotIn("t-1", result["cursors"])
        self.assertFalse(result["observations"][0]["complete"])
        self.assertIn("COLONY_MALFORMED_RESPONSE", result["errors"])

    def test_missing_anchor_is_incomplete_and_not_no_reply(self):
        result = collect(
            [thread()],
            {},
            fetch_json=lambda url: page(
                [comment(B1, actor_id=BUYER)], 1, False
            ),
        )

        self.assertEqual(result["events"], [])
        self.assertNotIn("t-1", result["cursors"])
        self.assertFalse(result["observations"][0]["complete"])
        self.assertIn("COLONY_ANCHOR_MISSING", result["errors"])

    def test_api_error_is_generic_and_preserves_other_success(self):
        def fetch_json(url):
            if f"/{POST}/" in url:
                raise RuntimeError("secret token and network details")
            return page([comment(ANCHOR, actor_id=OWN)], 1, False)

        bad = thread("bad", post=POST)
        good_post = "00000000-0000-4000-8000-303617b97302"
        good = thread("good", post=good_post, anchor="00000000-0000-4000-8000-00f765af1c54")
        good_anchor = comment(good["anchor_id"], actor_id=OWN)

        def good_or_bad(url):
            if f"/posts/{POST}/" in url:
                raise RuntimeError("secret token and network details")
            return page([good_anchor], 1, False)

        result = collect([bad, good], {}, fetch_json=good_or_bad)

        self.assertIn("good", result["cursors"])
        self.assertNotIn("bad", result["cursors"])
        self.assertEqual(result["events"], [])
        self.assertFalse(any("secret" in error.lower() for error in result["errors"]))
        self.assertIn("COLONY_FETCH_ERROR", result["errors"])

    def test_malformed_pagination_fails_closed(self):
        result = collect(
            [thread()],
            {},
            fetch_json=lambda url: page([comment(ANCHOR, actor_id=OWN)], 3, False),
        )

        self.assertEqual(result["events"], [])
        self.assertNotIn("t-1", result["cursors"])
        self.assertFalse(result["observations"][0]["complete"])
        self.assertIn("COLONY_INCOMPLETE_CONTEXT", result["errors"])

    def test_body_over_cap_fails_closed(self):
        oversized = "x" * (BODY_CAP + 1)
        result = collect(
            [thread()],
            {},
            fetch_json=lambda url: page(
                [comment(ANCHOR, actor_id=OWN), comment(B1, parent_id=ANCHOR, actor_id=BUYER, body=oversized)],
                2,
                False,
            ),
        )

        self.assertEqual(result["events"], [])
        self.assertNotIn("t-1", result["cursors"])
        self.assertIn("COLONY_BODY_LIMIT", result["errors"])

    def test_refuses_unapproved_colony_account_before_fetch(self):
        wrong_account = thread()
        wrong_account["account"] = "lookalike-account"
        calls = []

        result = collect(
            [wrong_account], {}, fetch_json=lambda url: calls.append(url)
        )

        self.assertEqual(calls, [])
        self.assertEqual(result["events"], [])
        self.assertNotIn("t-1", result["cursors"])
        self.assertIn("COLONY_INVALID_THREAD", result["errors"])

    def test_duplicate_context_uuid_cannot_claim_full_coverage(self):
        anchor = comment(ANCHOR, actor_id=OWN)
        result = collect(
            [thread()],
            {},
            fetch_json=lambda url: page([anchor, anchor], 2, False),
        )

        self.assertEqual(result["events"], [])
        self.assertNotIn("t-1", result["cursors"])
        self.assertFalse(result["observations"][0]["complete"])
        self.assertIn("COLONY_INCOMPLETE_CONTEXT", result["errors"])

    def test_malformed_thread_is_observed_without_network(self):
        calls = []
        result = collect(
            [{"id": "bad", "channel": "colony"}],
            {},
            fetch_json=lambda url: calls.append(url),
        )

        self.assertEqual(calls, [])
        self.assertEqual(result["events"], [])
        self.assertFalse(result["observations"][0]["complete"])
        self.assertIn("COLONY_INVALID_THREAD", result["errors"])


if __name__ == "__main__":
    unittest.main()
