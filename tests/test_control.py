import concurrent.futures
import copy
import json
from pathlib import Path
import tempfile
import threading
import unittest

from control import Blocked, Journal, digest, encode
from policy import PIN, POLICY


def payload(book):
    return {"mode": "SYNTHETIC_PAPER", "policy_version": POLICY, "upstream_commit": PIN,
            "book_revision": book["revision"], "before": book["state"],
            "after": {"cash": 7998.9, "positions": {"DEMO_A": 20}},
            "marks": {"DEMO_A": 100, "DEMO_B": 200},
            "orders": [{"ticker": "DEMO_A", "side": "buy", "quantity": 20, "price": 100}],
            "hypothetical_fills": [{"ticker": "DEMO_A", "side": "buy", "quantity": 20, "price": 100.05}],
            "simulated_nav": 9998.9}


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.now = 1800000000
        self.db = Path(self.temp.name) / "journal.sqlite3"
        self.j = Journal(self.db, clock=lambda: self.now)
        self.j.initialize({"cash": 10000, "positions": {}})

    def proposal(self, ttl=900):
        return self.j.propose(payload(self.j.book()), ttl=ttl)

    def approve(self, p):
        self.j.approve(p["id"], p["hash"], "local-test-operator")

    def test_unapproved_commit_preserves_book(self):
        p = self.proposal()
        before = self.j.book()
        with self.assertRaises(Blocked):
            self.j.commit_paper(p["id"], p["hash"])
        self.assertEqual(self.j.book(), before)

    def test_approved_exact_preview_commits_once(self):
        p = self.proposal()
        self.approve(p)
        self.j.commit_paper(p["id"], p["hash"])
        self.assertEqual(self.j.book()["revision"], 1)
        self.assertEqual(self.j.book()["state"], p["payload"]["after"])
        with self.assertRaises(Blocked):
            self.j.commit_paper(p["id"], p["hash"])

    def test_wrong_hash_rejected_before_approval(self):
        p = self.proposal()
        with self.assertRaises(Blocked):
            self.j.approve(p["id"], "wrong", "operator")

    def test_wrong_hash_rejected_after_approval(self):
        p = self.proposal()
        self.approve(p)
        with self.assertRaises(Blocked):
            self.j.commit_paper(p["id"], "wrong")

    def test_expired_approval_rejected(self):
        p = self.proposal(ttl=1)
        self.approve(p)
        self.now += 1
        with self.assertRaises(Blocked):
            self.j.commit_paper(p["id"], p["hash"])

    def test_expired_proposal_cannot_be_approved(self):
        p = self.proposal(ttl=1)
        self.now += 2
        with self.assertRaises(Blocked):
            self.approve(p)

    def test_stale_book_invalidates_other_approval(self):
        first, second = self.proposal(), self.proposal()
        self.approve(first)
        self.approve(second)
        self.j.commit_paper(first["id"], first["hash"])
        with self.assertRaises(Blocked):
            self.j.commit_paper(second["id"], second["hash"])

    def test_rejection_revokes_approval(self):
        p = self.proposal()
        self.approve(p)
        self.j.reject(p["id"])
        with self.assertRaises(Blocked):
            self.j.commit_paper(p["id"], p["hash"])

    def test_changed_payload_rejected(self):
        p = self.proposal()
        self.approve(p)
        changed = copy.deepcopy(p["payload"])
        changed["after"]["cash"] += 10
        with self.j.tx() as db:
            db.execute("UPDATE proposals SET payload=? WHERE id=?", (encode(changed), p["id"]))
        with self.assertRaises(ValueError):
            self.j.commit_paper(p["id"], p["hash"])

    def test_accounting_change_rejected_even_with_new_hash(self):
        changed = payload(self.j.book())
        changed["after"]["cash"] += 1
        with self.assertRaises(ValueError):
            self.j.propose(changed)

    def test_live_mode_refused(self):
        changed = payload(self.j.book())
        changed["mode"] = "LIVE"
        with self.assertRaises(ValueError):
            self.j.propose(changed)

    def test_unrecognized_policy_refused(self):
        changed = payload(self.j.book())
        changed["policy_version"] = "different"
        with self.assertRaises(ValueError):
            self.j.propose(changed)

    def test_risk_cap_refused(self):
        changed = payload(self.j.book())
        changed["orders"][0]["quantity"] = 30
        changed["hypothetical_fills"][0]["quantity"] = 30
        changed["after"] = {"cash": 6998.35, "positions": {"DEMO_A": 30}}
        changed["simulated_nav"] = 9998.35
        with self.assertRaisesRegex(ValueError, "risk limits"):
            self.j.propose(changed)

    def test_bad_numeric_values_refused(self):
        for value in (float("nan"), float("inf"), -1, True):
            changed = payload(self.j.book())
            changed["marks"]["DEMO_A"] = value
            with self.assertRaises(ValueError):
                self.j.propose(changed)

    def test_ledger_survives_new_connection(self):
        p = self.proposal()
        other = Journal(self.db, clock=lambda: self.now)
        self.assertEqual(other.proposal(p["id"])["hash"], p["hash"])
        self.assertEqual(other.verify_events(), 2)

    def test_event_tampering_detected(self):
        self.proposal()
        with self.j.tx() as db:
            db.execute("UPDATE events SET body='changed' WHERE seq=1")
        with self.assertRaises(Blocked):
            self.j.verify_events()

    def test_parallel_commits_record_only_once(self):
        p = self.proposal()
        self.approve(p)
        def commit():
            try:
                Journal(self.db, clock=lambda: self.now).commit_paper(p["id"], p["hash"])
                return True
            except Blocked:
                return False
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: commit(), range(2)))
        self.assertEqual(sum(results), 1)
        self.assertEqual(self.j.book()["revision"], 1)


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.j = Journal(Path(self.temp.name) / "costs.sqlite3", clock=lambda: 1800000000)
        from datetime import datetime, timezone
        self.period = datetime.fromtimestamp(1800000000, timezone.utc).strftime("%Y-%m")
        self.j.set_budget(self.period, 100)
        self.identity = dict(role="critic", provider="fixture", model="v1", prompt_version="1",
                             policy_version="1", input_hash="example-hash")

    def test_cache_avoids_second_worker_call(self):
        calls = []
        def worker():
            calls.append(1)
            return {"answer": "fixture"}, 20
        self.assertFalse(self.j.research(self.identity, 30, worker)["cached"])
        self.assertTrue(self.j.research(self.identity, 30, worker)["cached"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.j.budget(self.period)["accounted_cents"], 20)

    def test_cache_survives_new_journal(self):
        self.j.research(self.identity, 30, lambda: ({"answer": "fixture"}, 20))
        other = Journal(self.j.path, clock=self.j.clock)
        self.assertTrue(other.research(self.identity, 30, lambda: self.fail("cache missed"))["cached"])

    def test_model_prompt_policy_and_input_invalidate_cache(self):
        for field in ("model", "prompt_version", "policy_version", "input_hash", "role", "provider"):
            identity = {**self.identity, field: "different-" + field}
            self.assertFalse(self.j.research(identity, 0, lambda: ({}, 0))["cached"])

    def test_reservation_blocks_before_worker(self):
        with self.assertRaises(Blocked):
            self.j.research(self.identity, 101, lambda: self.fail("worker should not run"))

    def test_failed_call_keeps_conservative_reservation(self):
        def fail():
            raise RuntimeError("unknown provider result")
        with self.assertRaises(RuntimeError):
            self.j.research(self.identity, 80, fail)
        self.assertEqual(self.j.budget(self.period)["accounted_cents"], 80)
        with self.assertRaises(Blocked):
            self.j.research({**self.identity, "model": "second"}, 30, lambda: self.fail("budget failed"))
        with self.assertRaises(Blocked):
            self.j.research(self.identity, 0, lambda: self.fail("unsafe retry"))

    def test_overrun_records_actual_cost(self):
        with self.assertRaises(Blocked):
            self.j.research(self.identity, 80, lambda: ({}, 110))
        self.assertEqual(self.j.budget(self.period)["accounted_cents"], 110)
        with self.assertRaises(Blocked):
            self.j.research({**self.identity, "model": "next"}, 0, lambda: self.fail("overrun bypass"))

    def test_two_concurrent_requests_do_not_duplicate_call(self):
        entered, finish = threading.Event(), threading.Event()
        def slow():
            entered.set()
            self.assertTrue(finish.wait(3))
            return {"fixture": True}, 10
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.j.research, self.identity, 60, slow)
            self.assertTrue(entered.wait(3))
            with self.assertRaises(Blocked):
                self.j.research(self.identity, 60, lambda: self.fail("duplicate worker"))
            finish.set()
            self.assertFalse(first.result()["cached"])

    def test_invalid_costs_rejected(self):
        for invalid in (-1, float("nan"), 1.5, True):
            with self.assertRaises(Blocked):
                self.j.research(self.identity, invalid, lambda: self.fail("invalid cost"))

    def test_missing_identity_rejected(self):
        with self.assertRaises(Blocked):
            self.j.research({}, 0, lambda: self.fail("missing identity"))


if __name__ == "__main__":
    unittest.main()
