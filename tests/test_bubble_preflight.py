"""Exercise the Bubble preflight at its command-line boundary, without a Bubble account."""

import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "bubble_preflight.py"
TARGET = {"appname": "loader-demo", "appVersion": "test"}


def call(tool="rename_node", **fields):
    inputs = {**TARGET, **fields}
    return {"tool_name": "mcp__bubble__" + tool, "tool_input": inputs}


def proposal(*calls):
    return {
        "target": TARGET.copy(),
        "mode": "general",
        "intent": "Rename the video preview on the existing studio page.",
        "before": "Read the current page and preview element with get_node.",
        "verify": "Read back the label and run a fresh page issue check.",
        "checks": {},
        "calls": list(calls),
    }


class BubblePreflightTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = Path(folder.name)
        self.rename = call(nodeId="preview-element", name="Video preview")

    def command(self, mode, payload, *options):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), mode, "--project", str(self.project), *options],
            input=json.dumps(payload) if not isinstance(payload, str) else payload,
            text=True, capture_output=True, timeout=15,
        )

    def prepare(self, review, *options):
        return self.command("prepare", review, *options)

    def hook(self, operation, *options):
        return self.command("hook", {"hook_event_name": "PreToolUse", **operation}, *options)

    def allow(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def deny(self, result):
        self.assertEqual(result.returncode, 2, result)
        self.assertTrue(result.stderr.strip(), result)

    def reviewed(self, review, *options):
        result = self.prepare(review, *options)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_read_and_unrelated_tool_work_before_any_review(self):
        self.allow(self.hook(call("get_app_outline")))
        self.allow(self.hook({"tool_name": "mcp__calendar__create_event", "tool_input": {}}))

    def test_hook_probe_is_intercepted_and_normal_name_check_passes(self):
        probe = {"tool_name": "mcp__bubble__check_app_name", "tool_input": {"name": "bubble-preflight-hook-check"}}
        intercepted = self.hook(probe)
        self.deny(intercepted)
        self.assertIn("Probe intercepted", intercepted.stderr)
        self.allow(self.hook({**probe, "tool_input": {"name": "actual-project-name"}}))

    def test_write_requires_exact_review_and_can_be_used_once(self):
        self.deny(self.hook(self.rename))
        self.reviewed(proposal(self.rename))
        for change in ({"appname": "another-app"}, {"appVersion": "live"},
                       {"name": "Changed after review"}, {"nodeId": "other-element"}):
            with self.subTest(change=change):
                self.deny(self.hook({**self.rename, "tool_input": {**self.rename["tool_input"], **change}}))
        reordered = dict(reversed(list(self.rename["tool_input"].items())))
        self.allow(self.hook({**self.rename, "tool_input": reordered}))
        self.deny(self.hook(self.rename))

    def test_unknown_bubble_tool_denied_even_if_mentioned_in_review(self):
        future = call("future_write")
        self.assertNotEqual(self.prepare(proposal(future)).returncode, 0)
        self.deny(self.hook(future))

    def test_review_is_scoped_to_its_app_and_branch(self):
        for wrong_target in ({"appname": "other"}, {"appVersion": "feature-redesign"}):
            with self.subTest(wrong_target=wrong_target):
                operation = call("create_page", name="studio", **wrong_target)
                self.assertNotEqual(self.prepare(proposal(operation)).returncode, 0)
                self.deny(self.hook(operation))

    def test_valid_batch_is_consumed_as_one_call(self):
        operations = [{"op": "create_page", "name": "video_studio", "responsive": True}]
        batch = call("apply_changes", operations=operations)
        self.reviewed(proposal(batch))
        extra = operations + [{"op": "create_page", "name": "extra_page"}]
        self.deny(self.hook(call("apply_changes", operations=extra)))
        self.allow(self.hook(batch))
        self.deny(self.hook(batch))

    def test_bad_batch_cannot_leave_partial_permits(self):
        for ops in ([], [{}], [{"op": "future_write"}], [{"op": "install_plugin"}], "create_page"):
            with self.subTest(operations=ops):
                batch = call("apply_changes", operations=ops)
                result = self.prepare(proposal(self.rename, batch))
                self.assertNotEqual(result.returncode, 0, result)
                self.deny(self.hook(self.rename))
                self.deny(self.hook(batch))

    def test_review_validates_required_fields(self):
        for key in ("target", "mode", "intent", "before", "verify", "calls"):
            with self.subTest(field=key):
                review = proposal(self.rename)
                del review[key]
                self.assertNotEqual(self.prepare(review).returncode, 0)
                self.deny(self.hook(self.rename))

    def test_review_rejects_duplicate_call_or_ambiguous_json(self):
        self.assertNotEqual(self.prepare(proposal(self.rename, self.rename)).returncode, 0)
        duplicate_keys = '{"mode": "live-generation", ' + json.dumps(proposal(self.rename))[1:]
        self.assertNotEqual(self.prepare(duplicate_keys).returncode, 0)
        self.deny(self.hook(self.rename))

    def test_generation_and_preview_workflows_follow_their_review_mode(self):
        submit_type = "1789043147994x526977149156458500_current-AEV"
        submit = call("create_action", eventId="generate-requested", type=submit_type)
        review = proposal(submit)
        review.update(mode="showcase", checks={"showcase": "This page uses a saved film."})
        self.assertNotEqual(self.prepare(review).returncode, 0)
        self.deny(self.hook(submit))

        pause = call("create_action", eventId="preview-clicked", type="PauseWFClient")
        review["calls"] = [pause]
        self.reviewed(review)
        self.allow(self.hook(pause))

        review.update(mode="live-generation", calls=[submit])
        self.assertNotEqual(self.prepare(review).returncode, 0)
        self.deny(self.hook(submit))
        review["checks"] = {"generation": "Owner-only submit, approved model, one submission, and a saved request ID."}
        self.reviewed(review)
        self.allow(self.hook(submit))

    def test_showcase_blocks_generation_inside_a_batch_or_workflow_type_change(self):
        submit_type = "1789043147994x526977149156458500_1.1.0-AEV"
        operations = [
            call("apply_changes", operations=[{"op": "create_action", "type": submit_type, "eventId": "preview"}]),
            call("change_workflow_item_type", workflowItemId="preview-action", newType=submit_type),
        ]
        for operation in operations:
            with self.subTest(tool=operation["tool_name"]):
                review = proposal(operation)
                review.update(mode="showcase", checks={"showcase": "Show the saved film only."})
                self.assertNotEqual(self.prepare(review).returncode, 0)
                self.deny(self.hook(operation))

    def test_saved_showcase_cannot_use_provider_job_refresh(self):
        operation = call("create_action", eventId="preview", type="1789043147994x526977149156458500_current-AFN")
        review = proposal(operation)
        review.update(mode="showcase", checks={"showcase": "Preview should replay a saved file."})
        self.assertNotEqual(self.prepare(review).returncode, 0)
        self.deny(self.hook(operation))

    def test_branch_operations_bind_the_secondary_branch_name(self):
        cases = [
            ("sourceBranch", "test", call("create_branch", display="New film")),
            ("sourceBranch", "preview", call("create_branch", display="New film", **{"from": "preview"})),
            ("deleteBranch", "old-preview", call("delete_branch", name="old-preview", confirm=True)),
        ]
        for field, actual, operation in cases:
            with self.subTest(field=field, actual=actual):
                review = proposal(operation)
                review["checks"] = {"branch": "Reviewed the exact source and affected branch.",
                                    "destructive": "The user approved removal of the named preview if requested."}
                self.assertNotEqual(self.prepare(review).returncode, 0)
                review["target"][field] = "wrong-branch"
                self.assertNotEqual(self.prepare(review).returncode, 0)
                self.deny(self.hook(operation))
                review["target"][field] = actual
                self.reviewed(review)
                self.allow(self.hook(operation))

    def test_sensitive_changes_require_the_corresponding_checks(self):
        cases = [
            ("privacy", call("modify_privacy_rule", typeKey="custom.job", ruleId="owner", display="Owner")),
            ("destructive", call("delete_element", elementId="preview-element")),
            ("live", call("create_page", appVersion="live", name="studio")),
        ]
        for check, operation in cases:
            with self.subTest(check=check):
                review = proposal(operation)
                review["target"]["appVersion"] = operation["tool_input"]["appVersion"]
                self.assertNotEqual(self.prepare(review).returncode, 0)
                self.deny(self.hook(operation))
                review["checks"][check] = "Reviewed the specific affected scope against the user's request."
                self.reviewed(review)
                self.allow(self.hook(operation))

    def test_registered_custom_server_is_protected(self):
        alias = "creative-bubble"
        operation = {**self.rename, "tool_name": "mcp__creative-bubble__rename_node"}
        self.deny(self.hook(operation, "--server", alias))
        self.reviewed(proposal(operation), "--server", alias)
        self.allow(self.hook(operation, "--server", alias))

    def test_overlapping_rules_require_each_check(self):
        operation = call("delete_privacy_rule", typeKey="custom.job", ruleId="obsolete-rule")
        review = proposal(operation)
        for key in ("privacy", "destructive"):
            with self.subTest(key=key):
                review["checks"] = {key: "Reviewed removal of the obsolete permission rule."}
                self.assertNotEqual(self.prepare(review).returncode, 0)
                self.deny(self.hook(operation))
        review["checks"] = {
            "privacy": "The remaining owner rule keeps results private.",
            "destructive": "The user requested removal of this specific obsolete rule.",
        }
        self.reviewed(review)
        self.allow(self.hook(operation))

    def test_desktop_connector_bubble_tools_are_protected(self):
        operation = {**self.rename, "tool_name": "mcp__codex_apps__bubble_rename_node"}
        self.deny(self.hook(operation))
        self.reviewed(proposal(operation))
        self.allow(self.hook(operation))

    def test_missing_branch_targets_test_only(self):
        operation = call("create_page", name="preview")
        del operation["tool_input"]["appVersion"]
        wrong_branch = proposal(operation)
        wrong_branch["target"]["appVersion"] = "some-feature"
        self.assertNotEqual(self.prepare(wrong_branch).returncode, 0)
        self.reviewed(proposal(operation))
        self.allow(self.hook(operation))

    def test_expired_permit_cannot_be_used(self):
        self.reviewed(proposal(self.rename))
        old_time = time.time() - 61 * 60
        folder = self.project / ".fal-bubble" / "preflight"
        for path in folder.rglob("*"):
            if path.is_file():
                os.utime(path, (old_time, old_time))
        self.deny(self.hook(self.rename))

    def test_malformed_hook_input_denied(self):
        self.deny(self.command("hook", "{broken"))
        self.deny(self.hook({"tool_name": self.rename["tool_name"], "tool_input": []}))

    def test_concurrent_attempts_can_consume_a_permit_only_once(self):
        self.reviewed(proposal(self.rename))
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            attempts = list(pool.map(self.hook, [self.rename] * 4))
        self.assertEqual(sorted(r.returncode for r in attempts), [0, 2, 2, 2])

    def test_persisted_permits_omit_the_raw_payload(self):
        marker = "UNIQUE_PRIVATE_PROJECT_CAPTION_5976"
        operation = call(nodeId="preview-element", name=marker)
        self.reviewed(proposal(operation))
        files = [p for p in (self.project / ".fal-bubble" / "preflight").rglob("*") if p.is_file()]
        self.assertTrue(files, "Review did not persist a permit")
        for path in files:
            self.assertNotIn(marker.encode(), path.read_bytes(), path)


if __name__ == "__main__":
    unittest.main()
