#!/usr/bin/env python3
"""Black-box tests for the profile-local goal work store CLI."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "bin" / "goal_work.py"
PROFILE_HOME = Path(os.environ.get("HERMES_HOME", Path(__file__).resolve().parents[2]))
SCRATCH = PROFILE_HOME / "cache" / "scratch"


class GoalWorkCLITest(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.tempdir = tempfile.TemporaryDirectory(dir=SCRATCH)
        self.root = Path(self.tempdir.name) / "store"

    def tearDown(self):
        self.tempdir.cleanup()

    def run_cli(self, *args, timeout=30):
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.root), *args],
            text=True,
            capture_output=True,
            env=env,
            timeout=timeout,
        )

    def write_json(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def assert_ok(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        self.assertTrue(payload["ok"], payload)
        return payload

    def assert_error(self, result):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["ok"], payload)
        self.assertIn("error", payload)
        return payload

    def create(self, record, filename="input.json", timeout=30):
        path = self.write_json(filename, record)
        return self.run_cli("create", "--input", str(path), timeout=timeout)

    def patch(self, record_id, version, changes, filename="patch.json", timeout=30):
        path = self.write_json(filename, changes)
        return self.run_cli(
            "update", record_id, "--expected-version", str(version), "--patch", str(path), timeout=timeout
        )

    def test_create_show_and_list_hierarchical_graph(self):
        self.assert_ok(
            self.create(
                {
                    "id": "project-alpha",
                    "goal_id": 2,
                    "kind": "project",
                    "parent_id": None,
                    "title": "Source-grounded learning",
                    "owner": "founder",
                    "authority": "Complete the approved learning task.",
                }
            )
        )
        self.assert_ok(
            self.create(
                {
                    "id": "subgoal-alpha",
                    "goal_id": 2,
                    "kind": "subgoal",
                    "parent_id": "project-alpha",
                    "title": "Collect sources",
                    "owner": "agent",
                    "authority": "Collect the approved sources.",
                }
            )
        )
        task = self.assert_ok(
            self.create(
                {
                    "id": "task-alpha",
                    "goal_id": 2,
                    "kind": "task",
                    "parent_id": "subgoal-alpha",
                    "title": "Read source",
                    "owner": "agent",
                    "authority": "Read the approved source.",
                })
        )["record"]
        self.assertEqual(task["schema_version"], 1)
        self.assertEqual(task["scope"], "work")
        self.assertEqual(task["version"], 1)
        self.assertEqual(task["status"], "proposed")
        self.assertEqual(task["evidence"], [])

        shown = self.assert_ok(self.run_cli("show", "task-alpha"))["record"]
        self.assertEqual(shown, task)
        listed = self.assert_ok(self.run_cli("list", "--goal", "2"))["records"]
        self.assertEqual([item["id"] for item in listed], [
            "project-alpha", "subgoal-alpha", "task-alpha"
        ])
        self.assert_ok(self.run_cli("check"))

    def test_empty_store_lists_zero_records_without_mutating_real_store(self):
        listed = self.assert_ok(self.run_cli("list", "--goal", "2"))
        self.assertEqual(listed["records"], [])
        checked = self.assert_ok(self.run_cli("check"))
        self.assertEqual(checked["count"], 0)
        self.assertFalse(self.root.exists())

    def test_g3_scope_is_infrastructure_and_scope_cannot_be_overridden(self):
        record = {
            "id": "infra-root",
            "goal_id": 3,
            "kind": "project",
            "parent_id": None,
            "title": "G3 infrastructure",
            "owner": "agent",
            "authority": "Maintain the approved infrastructure record.",
        }
        created = self.assert_ok(self.create(record))["record"]
        self.assertEqual(created["scope"], "infrastructure")
        self.assert_error(self.create(dict(record, id="infra-bad", scope="work")))

    def test_checkpoint_and_next_action_are_strings(self):
        record = {
            "id": "scalar-fields",
            "goal_id": 2,
            "kind": "project",
            "parent_id": None,
            "title": "Scalar progress fields",
            "owner": "agent",
            "authority": "Record only the authorized task.",
            "checkpoint": "Completed the file audit.",
            "next_action": "Parent verifies the child cold-start result.",
        }
        created = self.assert_ok(self.create(record))["record"]
        self.assertEqual(created["checkpoint"], record["checkpoint"])
        self.assertEqual(created["next_action"], record["next_action"])
        self.assertEqual(created["acceptance"], [])

    def test_terminal_parent_with_terminal_history_remains_valid(self):
        self.assert_ok(
            self.create({
                "id": "history-parent",
                "goal_id": 2,
                "kind": "project",
                "parent_id": None,
                "title": "Archived project",
                "owner": "agent",
                "authority": "Close after checking descendants.",
                "status": "active",
            })
        )
        self.assert_ok(
            self.create({
                "id": "history-child",
                "goal_id": 2,
                "kind": "task",
                "parent_id": "history-parent",
                "title": "Archived task",
                "owner": "agent",
                "authority": "Close with evidence.",
            })
        )
        self.assert_ok(self.patch("history-child", 1, {"status": "ready"}))
        self.assert_ok(self.patch("history-child", 2, {"status": "active"}))
        self.assert_ok(self.patch("history-child", 3, {"status": "needs_review"}))
        self.assert_ok(
            self.patch("history-child", 4, {
                "status": "completed", "evidence": ["verified task result"]
            })
        )
        self.assert_ok(
            self.patch("history-parent", 1, {
                "status": "completed", "evidence": ["verified project result"]
            })
        )
        self.assertEqual(self.assert_ok(self.run_cli("check"))["count"], 2)
        self.assert_error(
            self.create({
                "id": "history-late-child",
                "goal_id": 2,
                "kind": "task",
                "parent_id": "history-parent",
                "title": "Must not reopen history",
                "owner": "agent",
                "authority": "No new grant.",
            })
        )

    def test_parent_terminal_transition_rejects_unresolved_proposed_descendant(self):
        self.assert_ok(self.create({
            "id": "proposed-parent", "goal_id": 2, "kind": "project", "parent_id": None,
            "title": "Proposed parent", "owner": "agent", "authority": "Test hierarchy invariant.",
        }))
        self.assert_ok(self.create({
            "id": "proposed-parent-child", "goal_id": 2, "kind": "task",
            "parent_id": "proposed-parent", "title": "Proposed child", "owner": "agent",
            "authority": "Test hierarchy invariant.",
        }))
        failure = self.assert_error(self.patch("proposed-parent", 1, {"status": "stopped"}))
        self.assertIn("descendant", failure["error"])
        parent = self.assert_ok(self.run_cli("show", "proposed-parent"))["record"]
        self.assertEqual(parent["status"], "proposed")
        self.assertEqual(self.assert_ok(self.run_cli("check"))["count"], 2)

    def test_stopped_parent_blocks_unknown_child_transition_to_review(self):
        self.assert_ok(self.create({
            "id": "stopped-parent", "goal_id": 2, "kind": "project", "parent_id": None,
            "title": "Stopped parent", "owner": "agent", "authority": "Test hierarchy invariant.",
            "status": "active",
        }))
        self.assert_ok(self.create({
            "id": "unknown-child", "goal_id": 2, "kind": "task", "parent_id": "stopped-parent",
            "title": "Uncertain child", "owner": "agent", "authority": "Test hierarchy invariant.",
        }))
        self.assert_ok(self.patch("unknown-child", 1, {"status": "ready"}))
        self.assert_ok(self.patch("unknown-child", 2, {"status": "active"}))
        self.assert_ok(self.patch("unknown-child", 3, {"status": "unknown"}))
        self.assert_ok(self.patch("stopped-parent", 1, {"status": "stopped"}))
        failure = self.assert_error(self.patch("unknown-child", 4, {"status": "needs_review"}))
        self.assertIn("descendant", failure["error"])
        child = self.assert_ok(self.run_cli("show", "unknown-child"))["record"]
        self.assertEqual(child["status"], "unknown")
        self.assertEqual(self.assert_ok(self.run_cli("check"))["count"], 2)

    def test_terminal_records_allow_only_monotonic_annotations(self):
        self.assert_ok(
            self.create({
                "id": "terminal-root",
                "goal_id": 2,
                "kind": "project",
                "parent_id": None,
                "title": "Stopped project",
                "owner": "agent",
                "authority": "Historical record only.",
                "status": "stopped",
            })
        )
        self.assert_error(self.patch("terminal-root", 1, {"title": "Reopened"}))
        annotated = self.assert_ok(
            self.patch("terminal-root", 1, {"evidence": ["stop receipt"], "uncertainties": ["outcome unknown"]})
        )["record"]
        self.assertEqual(annotated["status"], "stopped")
        self.assertEqual(annotated["evidence"], ["stop receipt"])
        self.assertEqual(annotated["uncertainties"], ["outcome unknown"])

    def test_ready_parent_does_not_admit_ready_or_active_descendant(self):
        self.assert_ok(self.create({
            "id": "merely-ready-parent", "goal_id": 2, "kind": "project", "parent_id": None,
            "title": "Ready parent is not active", "owner": "agent",
            "authority": "Test ancestor admission only.", "status": "ready",
        }))
        self.assert_ok(self.create({
            "id": "ready-parent-child", "goal_id": 2, "kind": "task",
            "parent_id": "merely-ready-parent", "title": "Child", "owner": "agent",
            "authority": "Test ancestor admission only.",
        }))
        failure = self.assert_error(self.patch("ready-parent-child", 1, {"status": "ready"}))
        self.assertIn("nonactive ancestor", failure["error"])
        child = self.assert_ok(self.run_cli("show", "ready-parent-child"))["record"]
        self.assertEqual(child["status"], "proposed")

    def test_nonactive_parent_blocks_descendant_activation(self):
        self.assert_ok(
            self.create({
                "id": "blocked-parent",
                "goal_id": 3,
                "kind": "project",
                "parent_id": None,
                "title": "G3 infrastructure dependency",
                "owner": "agent",
                "authority": "No runtime grant.",
                "status": "blocked",
            })
        )
        self.assert_ok(
            self.create({
                "id": "proposed-child",
                "goal_id": 3,
                "kind": "task",
                "parent_id": "blocked-parent",
                "title": "Await external prerequisite",
                "owner": "agent",
                "authority": "No runtime grant.",
            })
        )
        blocked = self.assert_error(self.patch("proposed-child", 1, {"status": "ready"}))
        self.assertIn("nonactive ancestor", blocked["error"])

    def test_nonterminal_parent_cannot_block_with_active_descendant(self):
        self.assert_ok(
            self.create({
                "id": "waiting-parent",
                "goal_id": 2,
                "kind": "project",
                "parent_id": None,
                "title": "Active project",
                "owner": "agent",
                "authority": "Track the authorized project.",
                "status": "active",
            })
        )
        self.assert_ok(
            self.create({
                "id": "running-child",
                "goal_id": 2,
                "kind": "task",
                "parent_id": "waiting-parent",
                "title": "Running child",
                "owner": "agent",
                "authority": "Track the authorized task.",
            })
        )
        self.assert_ok(self.patch("running-child", 1, {"status": "ready"}))
        self.assert_ok(self.patch("running-child", 2, {"status": "active"}))
        self.assert_error(self.patch("waiting-parent", 1, {"status": "blocked"}))

    def test_parent_cannot_stop_while_descendant_remains_active(self):
        self.assert_ok(
            self.create({
                "id": "parent-active",
                "goal_id": 2,
                "kind": "project",
                "parent_id": None,
                "title": "Project with active child",
                "owner": "agent",
                "authority": "Track only the authorized project.",
                "status": "active",
            })
        )
        self.assert_ok(
            self.create({
                "id": "child-active",
                "goal_id": 2,
                "kind": "task",
                "parent_id": "parent-active",
                "title": "Running task",
                "owner": "agent",
                "authority": "Track only the authorized task.",
            })
        )
        self.assert_ok(self.patch("child-active", 1, {"status": "ready"}))
        self.assert_ok(self.patch("child-active", 2, {"status": "active"}))
        self.assert_error(self.patch("parent-active", 1, {"status": "stopped"}))
        self.assert_ok(
            self.patch("child-active", 3, {
                "status": "unknown",
                "uncertainties": ["Runtime state after stop is not verified."],
            })
        )
        stopped = self.assert_ok(
            self.patch("parent-active", 1, {"status": "stopped"})
        )["record"]
        self.assertEqual(stopped["status"], "stopped")

    def test_terminal_parent_blocks_new_descendant_work(self):
        self.assert_ok(
            self.create({
                "id": "stopped-parent",
                "goal_id": 2,
                "kind": "project",
                "parent_id": None,
                "title": "Stopped project",
                "owner": "agent",
                "authority": "Historical record only.",
                "status": "stopped",
            })
        )
        failure = self.assert_error(
            self.create({
                "id": "late-child",
                "goal_id": 2,
                "kind": "task",
                "parent_id": "stopped-parent",
                "title": "Must not restart stopped work",
                "owner": "agent",
                "authority": "No new grant exists.",
            })
        )
        self.assertIn("terminal ancestor", failure["error"])

    def write_cycle_record(self, record_id, parent_id, status="proposed"):
        self.write_json(
            f"records/{record_id}.json",
            {
                "schema_version": 1,
                "id": record_id,
                "goal_id": 2,
                "kind": "subgoal",
                "parent_id": parent_id,
                "title": "Malformed cycle fixture",
                "scope": "work",
                "status": status,
                "owner": "agent",
                "authority": "Test cycle handling only.",
                "budget": "unspecified",
                "checkpoint": "",
                "next_action": "",
                "acceptance": [],
                "evidence": [],
                "artifacts": [],
                "uncertainties": [],
                "version": 1,
                "updated_at": "2026-11-30T00:00:00Z",
                "audit": [],
            },
        )

    def test_check_rejects_two_node_proposed_parent_cycle_without_hanging(self):
        self.write_cycle_record("proposed-cycle-a", "proposed-cycle-b")
        self.write_cycle_record("proposed-cycle-b", "proposed-cycle-a")
        result = self.run_cli("check", timeout=2)
        self.assertNotEqual(result.returncode, 124, "check timed out on a proposed parent cycle")
        failure = self.assert_error(result)
        self.assertIn("cycle", failure["error"])

    def test_update_rejects_two_node_active_parent_cycle_without_hanging(self):
        self.write_cycle_record("active-cycle-a", "active-cycle-b", status="active")
        self.write_cycle_record("active-cycle-b", "active-cycle-a", status="active")
        result = self.patch(
            "active-cycle-a", 1, {"title": "Still malformed"}, filename="cycle-patch.json", timeout=2
        )
        self.assertNotEqual(result.returncode, 124, "update timed out on an active parent cycle")
        failure = self.assert_error(result)
        self.assertIn("cycle", failure["error"])

    def test_create_rejects_existing_two_node_parent_cycles_without_hanging(self):
        for prefix, status in (("proposed-create-cycle", "proposed"), ("active-create-cycle", "active")):
            with self.subTest(status=status):
                self.write_cycle_record(f"{prefix}-a", f"{prefix}-b", status=status)
                self.write_cycle_record(f"{prefix}-b", f"{prefix}-a", status=status)
                result = self.create(
                    {
                        "id": f"{prefix}-new-child",
                        "goal_id": 2,
                        "kind": "task",
                        "parent_id": f"{prefix}-a",
                        "title": "New child against malformed store",
                        "owner": "agent",
                        "authority": "Test cycle handling only.",
                    },
                    filename=f"{prefix}-input.json",
                    timeout=2,
                )
                self.assertNotEqual(result.returncode, 124, "create timed out on an existing parent cycle")
                failure = self.assert_error(result)
                self.assertIn("cycle", failure["error"])

    def test_check_handles_a_deep_acyclic_parent_chain_without_hanging(self):
        self.write_cycle_record("deep-root", None)
        root = json.loads((self.root / "records/deep-root.json").read_text(encoding="utf-8"))
        root["kind"] = "project"
        self.write_json("records/deep-root.json", root)
        parent_id = "deep-root"
        for index in range(1100):
            record_id = f"deep-{index:04d}"
            self.write_cycle_record(record_id, parent_id)
            parent_id = record_id
        result = self.run_cli("check", timeout=10)
        self.assertNotEqual(result.returncode, 124, "check timed out on a deep acyclic parent chain")
        checked = self.assert_ok(result)
        self.assertEqual(checked["count"], 1101)

    def test_create_rejects_candidate_that_preserves_invalid_existing_graph(self):
        self.write_cycle_record("invalid-terminal-root", None)
        parent = json.loads((self.root / "records/invalid-terminal-root.json").read_text(encoding="utf-8"))
        parent.update(kind="project", status="stopped")
        self.write_json("records/invalid-terminal-root.json", parent)
        self.write_cycle_record("invalid-proposed-child", "invalid-terminal-root")
        result = self.create({
            "id": "unrelated-new-root", "goal_id": 2, "kind": "project", "parent_id": None,
            "title": "Must not preserve an invalid store", "owner": "agent",
            "authority": "Test full candidate graph validation only.",
        })
        failure = self.assert_error(result)
        self.assertIn("descendant", failure["error"])
        self.assertFalse((self.root / "records/unrelated-new-root.json").exists())

    def test_invalid_ids_types_schema_and_parent_rules_are_rejected(self):
        base = {
            "id": "valid-root",
            "goal_id": 1,
            "kind": "project",
            "parent_id": None,
            "title": "A project",
            "owner": "founder",
            "authority": "Do the approved project task.",
        }
        self.assert_error(self.create(dict(base, id="../escape")))
        self.assert_error(self.create(dict(base, id="bool-goal", goal_id=True)))
        self.assert_error(self.create(dict(base, id="extra-field", no_dispatch=True)))
        self.assert_error(self.create(dict(base, id="bad-kind", kind=[])))
        self.assert_error(self.create(dict(base, id="bad-status", status={})))
        self.assert_error(self.create(dict(base, id="bad-list", acceptance="not-a-list")))
        self.assert_error(self.create(dict(base, id="childless", kind="task")))
        self.assert_ok(self.create(base))
        self.assert_error(self.create(dict(base, id="duplicate-root", parent_id="valid-root")))
        self.assert_error(
            self.create({
                "id": "bad-parent-kind",
                "goal_id": 1,
                "kind": "task",
                "parent_id": "bad-parent-kind",
                "title": "Cycle attempt",
                "owner": "agent",
                "authority": "Not allowed.",
            })
        )
        self.assert_error(
            self.create({
                "id": "missing-parent",
                "goal_id": 1,
                "kind": "subgoal",
                "parent_id": "no-such-parent",
                "title": "Missing parent",
                "owner": "agent",
                "authority": "Not allowed.",
            })
        )
        self.assert_error(self.run_cli("update", "valid-root", "--patch", "unused.json"))

    def test_update_uses_expected_version_and_preserves_evidence_and_uncertainty(self):
        self.assert_ok(
            self.create({
                "id": "version-root",
                "goal_id": 2,
                "kind": "project",
                "parent_id": None,
                "title": "Versioned project",
                "owner": "agent",
                "authority": "Update the approved record.",
                "uncertainties": ["initial unknown"],
            })
        )
        updated = self.assert_ok(
            self.patch(
                "version-root",
                1,
                {"title": "Updated title", "uncertainties": ["new unknown"], "evidence": ["source A"]},
            )
        )["record"]
        self.assertEqual(updated["version"], 2)
        self.assertEqual(updated["evidence"], ["source A"])
        self.assertEqual(updated["uncertainties"], ["initial unknown", "new unknown"])
        self.assertEqual(len(updated["audit"]), 1)
        self.assertEqual(updated["audit"][0]["version"], 2)
        self.assert_error(
            self.patch("version-root", 1, {"title": "stale"}, filename="stale.json")
        )
        shown = self.assert_ok(self.run_cli("show", "version-root"))["record"]
        self.assertEqual(shown["title"], "Updated title")
        self.assertEqual(shown["version"], 2)

    def test_completion_requires_evidence_and_terminal_resurrection_is_refused(self):
        self.assert_ok(
            self.create({
                "id": "completion-root",
                "goal_id": 1,
                "kind": "project",
                "parent_id": None,
                "title": "Completion project",
                "owner": "agent",
                "authority": "Complete only with evidence.",
            })
        )
        self.assert_error(self.patch("completion-root", 1, {"status": "completed"}))
        completed = self.assert_ok(
            self.patch("completion-root", 1, {"status": "completed", "evidence": ["verified output"]})
        )["record"]
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(completed["evidence"], ["verified output"])
        self.assert_error(self.patch("completion-root", 2, {"status": "active"}))
        annotated = self.assert_ok(
            self.patch("completion-root", 2, {"evidence": ["additional output"], "uncertainties": ["follow-up"]})
        )["record"]
        self.assertEqual(annotated["status"], "completed")
        self.assertEqual(annotated["evidence"], ["verified output", "additional output"])
        self.assertEqual(annotated["uncertainties"], ["follow-up"])

    def test_two_concurrent_updates_from_same_version_only_one_succeeds(self):
        self.assert_ok(
            self.create({
                "id": "concurrent-root",
                "goal_id": 2,
                "kind": "project",
                "parent_id": None,
                "title": "Concurrent project",
                "owner": "agent",
                "authority": "Update this approved record.",
            })
        )
        patch_a = self.write_json("patch-a.json", {"title": "winner A"})
        patch_b = self.write_json("patch-b.json", {"title": "winner B"})
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        command = [
            sys.executable, str(SCRIPT), "--root", str(self.root), "update", "concurrent-root",
            "--expected-version", "1", "--patch",
        ]
        processes = [
            subprocess.Popen(command + [str(patch_a)], text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env),
            subprocess.Popen(command + [str(patch_b)], text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env),
        ]
        results = [process.communicate(timeout=20) for process in processes]
        self.assertEqual(sorted(process.returncode for process in processes), [0, 1])
        payloads = [json.loads(stdout) for stdout, _ in results]
        self.assertEqual(sum(payload["ok"] for payload in payloads), 1)
        self.assertEqual(sum(not payload["ok"] for payload in payloads), 1)
        final = self.assert_ok(self.run_cli("show", "concurrent-root"))["record"]
        self.assertEqual(final["version"], 2)
        self.assertIn(final["title"], {"winner A", "winner B"})

    def test_check_detects_corrupt_schema_and_orphan_record(self):
        created = self.assert_ok(
            self.create({
                "id": "check-root",
                "goal_id": 2,
                "kind": "project",
                "parent_id": None,
                "title": "Check project",
                "owner": "agent",
                "authority": "Check the approved record.",
            })
        )["record"]
        corrupt = dict(created, id="orphan-record", parent_id="missing-parent")
        self.write_json("records/orphan-record.json", corrupt)
        failure = self.assert_error(self.run_cli("check"))
        self.assertIn("parent", failure["error"])
        self.write_json("records/bad-schema.json", {"schema_version": 99})
        failure = self.assert_error(self.run_cli("check"))
        self.assertIn("invalid record schema", failure["error"])

    def test_package_check_requires_ready_contract_and_completed_dependencies(self):
        self.assert_ok(self.create({
            "id": "package-project", "goal_id": 2, "kind": "project", "parent_id": None,
            "title": "Package harness fixture", "owner": "agent",
            "authority": "Test package validation only.", "status": "active",
        }))
        self.assert_ok(self.create({
            "id": "package-prereq", "goal_id": 2, "kind": "task", "parent_id": "package-project",
            "title": "Prerequisite", "owner": "agent", "authority": "Test fixture only.",
        }))
        self.assert_ok(self.patch("package-prereq", 1, {"status": "ready"}))
        self.assert_ok(self.patch("package-prereq", 2, {"status": "active"}))
        self.assert_ok(self.patch("package-prereq", 3, {"status": "needs_review"}))
        self.assert_ok(self.patch(
            "package-prereq", 4,
            {"status": "completed", "evidence": ["scratch fixture evidence"]},
        ))
        record = {
            "id": "package-ready", "goal_id": 2, "kind": "task", "parent_id": "package-project",
            "title": "Bounded package", "owner": "agent", "authority": "Test fixture only.",
            "budget": "unspecified",
            "checkpoint": "Inputs: fixture input\nDeliverable: verified fixture output\nWrite scope: scratch store only\nDependencies: package-prereq",
            "next_action": "Run the fixture check.",
            "acceptance": ["The output matches the fixture contract."],
        }
        self.assert_ok(self.create(record))
        self.assert_ok(self.patch("package-ready", 1, {"status": "ready"}))
        checked = self.assert_ok(self.run_cli("package-check", "package-ready"))
        self.assertTrue(checked["valid"])
        self.assertEqual(checked["stage"], "ready")
        self.assertEqual(checked["dependencies"], ["package-prereq"])

        self.assert_ok(self.create(dict(record, id="package-not-done")))
        self.assert_ok(self.patch("package-not-done", 1, {"status": "ready"}))
        self.assert_ok(self.create(dict(
            record, id="package-blocked-dep",
            checkpoint=record["checkpoint"].replace("package-prereq", "package-not-done"),
        )))
        self.assert_ok(self.patch("package-blocked-dep", 1, {"status": "ready"}))
        failure = self.assert_error(self.run_cli("package-check", "package-blocked-dep"))
        self.assertIn("dependency is not completed", failure["error"])

        self.assert_ok(self.create(dict(record, id="package-missing-contract", checkpoint="Inputs: x\nDeliverable: y")))
        self.assert_ok(self.patch("package-missing-contract", 1, {"status": "ready"}))
        failure = self.assert_error(self.run_cli("package-check", "package-missing-contract"))
        self.assertIn("Write Scope", failure["error"])

        self.assert_ok(self.create(dict(
            record, id="package-placeholder-acceptance",
            acceptance=["Replace with observable checks."],
        )))
        self.assert_ok(self.patch("package-placeholder-acceptance", 1, {"status": "ready"}))
        failure = self.assert_error(self.run_cli("package-check", "package-placeholder-acceptance"))
        self.assertIn("placeholder", failure["error"])

    def test_package_completion_check_requires_review_and_evidence(self):
        self.assert_ok(self.create({
            "id": "review-project", "goal_id": 2, "kind": "project", "parent_id": None,
            "title": "Review fixture", "owner": "agent", "authority": "Test package validator only.",
            "status": "active",
        }))
        record = {
            "id": "review-task", "goal_id": 2, "kind": "task", "parent_id": "review-project",
            "title": "Reviewable package", "owner": "agent", "authority": "Test fixture only.",
            "checkpoint": "Inputs: fixture\nDeliverable: checked output\nWrite scope: scratch only\nDependencies: none",
            "next_action": "Independent reviewer inspects the evidence.",
            "acceptance": ["A reviewer confirms the output passes."],
        }
        self.assert_ok(self.create(record))
        self.assert_error(self.run_cli("package-check", "review-task", "--completion"))
        self.assert_ok(self.patch("review-task", 1, {"status": "ready"}))
        self.assert_ok(self.patch("review-task", 2, {"status": "active"}))
        self.assert_ok(self.patch("review-task", 3, {"status": "needs_review"}))
        failure = self.assert_error(self.run_cli("package-check", "review-task", "--completion"))
        self.assertIn("evidence", failure["error"])
        self.assert_ok(self.patch("review-task", 4, {"evidence": ["scratch://verified-output"]}))
        checked = self.assert_ok(self.run_cli("package-check", "review-task", "--completion"))
        self.assertTrue(checked["valid"])
        self.assertEqual(checked["stage"], "completion_review")
        self.assertFalse(checked["evidence_verified"])

    def test_package_completion_rejects_blank_evidence_and_direct_completion_jump(self):
        self.assert_ok(self.create({
            "id": "gate-project", "goal_id": 2, "kind": "project", "parent_id": None,
            "title": "Completion gate fixture", "owner": "agent", "authority": "Test lifecycle only.",
            "status": "active",
        }))
        package = {
            "id": "gate-task", "goal_id": 2, "kind": "task", "parent_id": "gate-project",
            "title": "Completion-gated package", "owner": "agent", "authority": "Test lifecycle only.",
            "checkpoint": "Inputs: fixture\nDeliverable: checked output\nWrite scope: scratch only\nDependencies: none",
            "next_action": "Run the lifecycle fixture.",
            "acceptance": ["The fixture output is independently inspected."],
            "status": "proposed",
        }
        self.assert_ok(self.create(package))
        self.assert_ok(self.create(dict(
            package, id="blank-evidence-task"
        )))
        self.assert_ok(self.patch("blank-evidence-task", 1, {"status": "ready"}))
        self.assert_ok(self.patch("blank-evidence-task", 2, {"status": "active"}))
        self.assert_ok(self.patch("blank-evidence-task", 3, {"status": "needs_review"}))
        blank = self.assert_error(self.patch(
            "blank-evidence-task", 4, {"evidence": [""]}
        ))
        self.assertIn("evidence", blank["error"])

        direct = self.assert_error(self.patch(
            "gate-task", 1, {"status": "completed", "evidence": ["direct jump"]}
        ))
        self.assertIn("transition", direct["error"])

    def test_task_records_start_proposed_and_follow_completion_review_transitions(self):
        self.assert_ok(self.create({
            "id": "task-lifecycle-project", "goal_id": 2, "kind": "project", "parent_id": None,
            "title": "Task lifecycle fixture", "owner": "agent", "authority": "Test lifecycle only.",
            "status": "active",
        }))
        task = {
            "id": "lifecycle-task", "goal_id": 2, "kind": "task", "parent_id": "task-lifecycle-project",
            "title": "Lifecycle task", "owner": "agent", "authority": "Test lifecycle only.",
        }
        direct = self.assert_error(self.create(dict(
            task, status="completed", evidence=["claimed without review"]
        )))
        self.assertIn("proposed", direct["error"])

        self.assert_ok(self.create(task))
        self.assert_error(self.patch("lifecycle-task", 1, {"status": "completed", "evidence": ["claimed"]}))
        self.assert_ok(self.patch("lifecycle-task", 1, {"status": "ready"}))
        self.assert_ok(self.patch("lifecycle-task", 2, {"status": "active"}))
        self.assert_error(self.patch("lifecycle-task", 3, {"status": "completed", "evidence": ["skipped review"]}))
        self.assert_ok(self.patch("lifecycle-task", 3, {"status": "needs_review"}))
        completed = self.assert_ok(self.patch(
            "lifecycle-task", 4, {"status": "completed", "evidence": ["independently reviewed result"]}
        ))["record"]
        self.assertEqual(completed["status"], "completed")

    def test_package_check_rejects_non_task_and_unready_status(self):
        self.assert_ok(self.create({
            "id": "unready-project", "goal_id": 1, "kind": "project", "parent_id": None,
            "title": "Project", "owner": "agent", "authority": "Test only.",
        }))
        failure = self.assert_error(self.run_cli("package-check", "unready-project"))
        self.assertIn("task", failure["error"])
        self.assert_error(self.run_cli("package-check", "missing-task"))

    def test_package_check_rejects_placeholder_authority_and_next_action(self):
        self.assert_ok(self.create({
            "id": "placeholder-contract-project", "goal_id": 2, "kind": "project", "parent_id": None,
            "title": "Placeholder contract fixture", "owner": "agent",
            "authority": "Test preflight only.", "status": "active",
        }))
        package = {
            "goal_id": 2, "kind": "task", "parent_id": "placeholder-contract-project",
            "title": "Placeholder field fixture", "owner": "agent",
            "authority": "Test fixture authority.",
            "checkpoint": "Inputs: fixture\nDeliverable: checked output\nWrite scope: scratch only\nDependencies: none",
            "next_action": "Run the fixture validation.",
            "acceptance": ["The structural checker rejects placeholder contract fields."],
        }
        for record_id, field, placeholder in (
            ("placeholder-authority", "authority", "Replace with exact grant."),
            ("placeholder-next-action", "next_action", "TODO: run the check"),
        ):
            with self.subTest(field=field):
                self.assert_ok(self.create(dict(package, id=record_id, **{field: placeholder})))
                self.assert_ok(self.patch(record_id, 1, {"status": "ready"}))
                failure = self.assert_error(self.run_cli("package-check", record_id))
                self.assertIn(field, failure["error"].lower())

    def test_package_check_does_not_create_a_lock_file(self):
        self.assert_ok(self.create({
            "id": "read-only-preflight-project", "goal_id": 2, "kind": "project", "parent_id": None,
            "title": "Read-only preflight fixture", "owner": "agent",
            "authority": "Test lock side effect only.", "status": "active",
        }))
        package = {
            "id": "read-only-preflight-task", "goal_id": 2, "kind": "task",
            "parent_id": "read-only-preflight-project", "title": "Read-only package",
            "owner": "agent", "authority": "Test fixture only.",
            "checkpoint": "Inputs: fixture\nDeliverable: checked output\nWrite scope: scratch only\nDependencies: none",
            "next_action": "Run a read-only preflight.",
            "acceptance": ["The checker returns a valid structural preflight."],
        }
        self.assert_ok(self.create(package))
        self.assert_ok(self.patch("read-only-preflight-task", 1, {"status": "ready"}))
        lock_path = self.root / ".goal_work.lock"
        lock_path.unlink()
        checked = self.assert_ok(self.run_cli("package-check", "read-only-preflight-task"))
        self.assertTrue(checked["valid"])
        self.assertFalse(lock_path.exists(), "read-only preflight must not create a lock file")

    def test_help_and_cli_errors_are_machine_readable(self):
        help_result = self.run_cli("--help")
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("create", help_result.stdout)
        self.assertIn("update", help_result.stdout)
        self.assertIn("atomic replacement", help_result.stdout)
        self.assertIn("package-check", help_result.stdout)
        missing = self.run_cli("update", "some-id", "--patch", "missing.json")
        payload = self.assert_error(missing)
        self.assertIn("expected-version", payload["error"])


if __name__ == "__main__":
    unittest.main()
