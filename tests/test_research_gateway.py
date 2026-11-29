"""Gateway admission, exact cache identity, usage and failure accounting; no vendor calls."""
from dataclasses import replace
from datetime import datetime, timezone
import concurrent.futures
import json
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from unittest.mock import patch

from control import Blocked, Journal, digest
from research_gateway import Limits, ProviderReply, Rates, ResearchGateway, SimulatedAdapter


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        for method in ("connect", "connect_ex"):
            guard = patch.object(socket.socket, method, side_effect=AssertionError("Network forbidden"))
            guard.start()
            self.addCleanup(guard.stop)
        self.now = 1800000000
        self.period = datetime.fromtimestamp(self.now, timezone.utc).strftime("%Y-%m")
        self.j = Journal(Path(self.temp.name) / "gateway.sqlite3", clock=lambda: self.now)
        self.j.set_budget(self.period, 10_000)
        self.calls = []
        self.limits = Limits(max_input_bytes=1000, max_output_tokens=20,
                             max_output_bytes=100, max_reservation_cents=2000)
        self.adapter = SimulatedAdapter("fixture-v1", "1", Rates("invented-1", 1_000_000, 1_000_000),
                                        self.reply)
        self.g = ResearchGateway(self.j, self.adapter, limits=self.limits)
        self.request = dict(role="analyst", prompt="Check evidence", evidence={"value": "123.45"},
                            cutoff="2026-11-29T04:30:00+00:00", prompt_version="1", policy_version="1")

    def reply(self, request):
        self.calls.append(request)
        return ProviderReply({"finding": "fixture only"}, request.input_tokens, 5, "fixture-request-1")

    def rows(self):
        with self.j.tx() as db:
            return [dict(row) for row in db.execute("SELECT * FROM research")]

    def used(self):
        return self.j.budget(self.period)["accounted_cents"]

    def with_handler(self, handler):
        return ResearchGateway(self.j, replace(self.adapter, handler=handler), limits=self.limits)

    def test_rounds_combined_fractional_cent_once_and_never_uses_float(self):
        rate = Rates("tiny", 1, 1)
        self.assertEqual(rate.cost(0, 0), 0)
        self.assertEqual(rate.cost(1, 1), 1)
        self.assertEqual(rate.cost(500000, 500000), 1)
        self.assertEqual(rate.cost(500001, 500000), 2)
        self.assertEqual(rate.cost(10**18, 0), 10**12)

    def test_records_usage_identity_and_cost_then_reuses_persistent_cache(self):
        first = self.g.run(**self.request)
        receipt = first["receipt"]
        self.assertEqual(receipt["mode"], "SIMULATED")
        self.assertEqual(receipt["identity"]["provider"], "fixture")
        self.assertEqual(receipt["response_hash"], digest(receipt["response"]))
        self.assertEqual(receipt["usage"]["output_tokens"], 5)
        self.assertEqual(self.used(), self.calls[0].input_tokens + 5)
        other = ResearchGateway(Journal(self.j.path, clock=self.j.clock), self.adapter, limits=self.limits)
        second = other.run(**self.request)
        self.assertTrue(second["cached"])
        self.assertEqual(second["call_cost_cents"], 0)
        self.assertEqual(second["receipt"], receipt)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(json.loads(self.rows()[0]["response"]), receipt)

    def test_actual_prompt_evidence_cutoff_and_all_versions_invalidate_cache(self):
        self.g.run(**self.request)
        changes = {"prompt": "Changed without version bump", "evidence": {"value": "124.45"},
                   "cutoff": "2026-11-29T05:30:00Z", "role": "critic",
                   "prompt_version": "2", "policy_version": "2"}
        for key, value in changes.items():
            with self.subTest(key=key):
                self.assertFalse(self.g.run(**{**self.request, key: value})["cached"])
        for adapter in (replace(self.adapter, model="fixture-v2"), replace(self.adapter, version="2"),
                        replace(self.adapter, rates=Rates("invented-1", 900000, 1000000))):
            self.assertFalse(ResearchGateway(self.j, adapter, limits=self.limits).run(**self.request)["cached"])
        limits = replace(self.limits, max_output_tokens=21)
        self.assertFalse(ResearchGateway(self.j, self.adapter, limits=limits).run(**self.request)["cached"])
        self.assertEqual(len(self.calls), 11)

    def test_equivalent_json_key_order_and_utc_cutoff_reuse_cache(self):
        request = {**self.request, "evidence": {"a": 1, "b": 2}}
        self.g.run(**request)
        other = {**request, "evidence": {"b": 2, "a": 1}, "cutoff": "2026-11-28T23:30:00-05:00"}
        self.assertTrue(self.g.run(**other)["cached"])
        self.assertEqual(len(self.calls), 1)

    def test_changed_limits_are_enforced_before_cache_lookup(self):
        self.g.run(**self.request)
        for limits in (replace(self.limits, max_input_bytes=1),
                       replace(self.limits, max_reservation_cents=1)):
            with self.subTest(limits=limits), self.assertRaises(Blocked):
                ResearchGateway(self.j, self.adapter, limits=limits).run(**self.request)
        self.assertEqual(len(self.calls), 1)

    def test_utf8_size_is_checked_and_request_is_frozen(self):
        with self.assertRaises(Blocked):
            self.g.run(**{**self.request, "prompt": "🙂" * 300})
        self.assertEqual(self.calls, [])
        self.g.run(**self.request)
        request = self.calls[0]
        self.assertEqual(request.input_tokens, len(request.input_json.encode("utf-8")))
        self.assertEqual(request.max_output_tokens, 20)
        self.assertEqual(json.loads(request.input_json)["evidence"], self.request["evidence"])
        with self.assertRaises(AttributeError):
            request.max_output_tokens = 100

    def test_invalid_requests_never_reach_handler_or_ledger(self):
        for key, value in (("role", "broker"), ("prompt", ""), ("evidence", {}),
                           ("evidence", {"value": float("nan")}), ("cutoff", "2026-11-29"),
                           ("cutoff", "bad"), ("policy_version", ""), ("prompt_version", None)):
            with self.subTest(key=key, value=value), self.assertRaises(Blocked):
                self.g.run(**{**self.request, key: value})
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.calls, [])

    def test_budget_must_exist_and_reservation_is_admitted_before_handler(self):
        with self.j.tx() as db:
            db.execute("DELETE FROM budgets")
        with self.assertRaises(Blocked):
            self.g.run(**self.request)
        self.j.set_budget(self.period, 1)
        with self.assertRaises(Blocked):
            self.g.run(**self.request)
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.calls, [])

    def test_reservation_is_committed_before_callback_and_actual_releases_unused_amount(self):
        def handler(request):
            self.assertEqual(self.used(), request.input_tokens + 20)
            return self.reply(request)
        self.with_handler(handler).run(**self.request)
        self.assertEqual(self.used(), self.calls[0].input_tokens + 5)

    def test_handler_failure_retains_reservation_and_blocks_automatic_retry(self):
        def failure(request):
            raise TimeoutError("uncertain fixture response")
        with self.assertRaises(TimeoutError):
            self.with_handler(failure).run(**self.request)
        row = self.rows()[0]
        self.assertEqual(row["status"], "UNCERTAIN")
        self.assertEqual(self.used(), row["reserved"])
        with self.assertRaisesRegex(Blocked, "reconciliation"):
            self.g.run(**self.request)
        self.assertEqual(self.calls, [])

    def test_missing_or_invalid_usage_never_creates_a_successful_cache_entry(self):
        for usage in (None, True, -1, 1.5):
            request = {**self.request, "prompt_version": str(usage)}
            def invalid(req):
                return ProviderReply({}, req.input_tokens, usage, "fixture-id")
            with self.subTest(usage=usage), self.assertRaises(Blocked):
                self.with_handler(invalid).run(**request)
        self.assertTrue(all(row["status"] == "UNCERTAIN" for row in self.rows()))

    def test_response_without_usage_keeps_the_reservation(self):
        with self.assertRaisesRegex(Blocked, "usage receipt"):
            self.with_handler(lambda request: {}).run(**self.request)
        self.assertEqual(self.rows()[0]["status"], "UNCERTAIN")

    def test_invalid_output_records_known_cost_but_is_not_returned_or_retried(self):
        cases = (({"text": "x" * 200}, 5, "valid-id", "OUTPUT_BYTE_LIMIT"),
                 ({"value": float("nan")}, 5, "valid-id", "NON_JSON_RESPONSE"),
                 ({}, 5, "", "INVALID_REQUEST_ID"))
        for i, (body, tokens, request_id, reason) in enumerate(cases):
            request = {**self.request, "prompt_version": str(i)}
            def invalid(req):
                return ProviderReply(body, req.input_tokens, tokens, request_id)
            gateway = self.with_handler(invalid)
            with self.subTest(reason=reason), self.assertRaisesRegex(Blocked, reason):
                gateway.run(**request)
            with self.assertRaisesRegex(Blocked, reason):
                self.g.run(**request)
        for row in self.rows():
            receipt = json.loads(row["response"])
            self.assertEqual(receipt["status"], "REJECTED")
            self.assertIsNone(receipt["response"])
            self.assertIsNotNone(row["actual"])
        self.assertEqual(self.calls, [])

    def test_overrun_records_reported_usage_and_cost_and_blocks_repeat(self):
        def overrun(request):
            return ProviderReply({}, request.input_tokens, 21, "fixture-overrun")
        with self.assertRaisesRegex(Blocked, "exceeded reservation"):
            self.with_handler(overrun).run(**self.request)
        row = self.rows()[0]
        self.assertEqual(row["status"], "OVERRUN")
        self.assertEqual(row["actual"], row["reserved"] + 1)
        self.assertEqual(json.loads(row["response"])["usage"]["output_tokens"], 21)
        with self.assertRaisesRegex(Blocked, "reconciliation"):
            self.g.run(**self.request)

    def test_mismatched_input_usage_is_recorded_and_response_rejected(self):
        def mismatch(request):
            return ProviderReply({}, request.input_tokens - 1, 5, "fixture-mismatch")
        with self.assertRaisesRegex(Blocked, "INPUT_USAGE_MISMATCH"):
            self.with_handler(mismatch).run(**self.request)
        self.assertIsNotNone(self.rows()[0]["actual"])

    def test_concurrent_identical_gateway_requests_invoke_handler_once(self):
        entered, finish = threading.Event(), threading.Event()
        def slow(request):
            entered.set()
            self.assertTrue(finish.wait(5))
            return self.reply(request)
        gateway = self.with_handler(slow)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(gateway.run, **self.request)
            self.assertTrue(entered.wait(5))
            with self.assertRaisesRegex(Blocked, "in progress"):
                gateway.run(**self.request)
            finish.set()
            self.assertFalse(first.result()["cached"])
        self.assertEqual(len(self.calls), 1)

    def test_zero_cost_does_not_bypass_the_output_token_limit(self):
        adapter = replace(self.adapter, rates=Rates("free", 0, 0),
                          handler=lambda req: ProviderReply({}, req.input_tokens, 21, "fixture-free"))
        with self.assertRaisesRegex(Blocked, "OUTPUT_TOKEN_LIMIT"):
            ResearchGateway(self.j, adapter, limits=self.limits).run(**self.request)
        receipt = json.loads(self.rows()[0]["response"])
        self.assertEqual(receipt["status"], "REJECTED")
        self.assertEqual(self.used(), 0)

    def test_invalid_configuration_and_non_simulated_adapter_are_blocked(self):
        with self.assertRaises(AttributeError):
            self.g.limits = Limits(max_output_tokens=10_000)
        with self.assertRaises(AttributeError):
            self.g.adapter = replace(self.adapter, rates=Rates("other", 0, 0))
        for value in (True, -1, 1.5):
            with self.subTest(value=value), self.assertRaises(Blocked):
                Rates("bad", value, 0)
            with self.assertRaises(Blocked):
                Limits(max_input_bytes=value)
        with self.assertRaises(Blocked):
            ResearchGateway(self.j, object())


if __name__ == "__main__":
    unittest.main()
