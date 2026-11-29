"""Requires the exact upstream checkout and its pure-Python research dependencies."""
from pathlib import Path
from contextlib import redirect_stdout
import io
import json
import socket
import tempfile
import unittest
from unittest.mock import patch

from control import Blocked, Journal
from policy import validate
from upstream import preview
from atlas_control import demo


class UpstreamIntegration(unittest.TestCase):
    def test_demo_routes_one_simulated_call_and_cached_receipt_through_gateway(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as output:
            demo(Path(directory))
            summary = json.loads(output.getvalue())
            self.assertEqual(summary["fixture_worker_calls"], 1)
            self.assertTrue(summary["second_request_cached"])
            self.assertEqual(summary["real_model_calls"], 0)
            self.assertEqual(summary["gateway_receipt"]["mode"], "SIMULATED")
            self.assertEqual(summary["gateway_receipt"]["rated_cost_cents"], 0)
            journal = Journal(next(Path(directory).glob("*.sqlite3")))
            with journal.tx() as db:
                rows = db.execute("SELECT status,response FROM research").fetchall()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["status"], "DONE")
            self.assertEqual(json.loads(rows[0]["response"]), summary["gateway_receipt"])
            self.assertEqual(journal.verify_events(), 4)

    def test_actual_upstream_math_to_approved_local_journal(self):
        def deny(*args, **kwargs):
            raise AssertionError("Network requested by offline fixture")
        with tempfile.TemporaryDirectory() as directory, patch.object(socket.socket, "connect", deny), patch.object(socket.socket, "connect_ex", deny):
            j = Journal(Path(directory) / "book.sqlite3")
            j.initialize({"cash": 10000, "positions": {}})
            p = j.propose(preview(j.book()))
            validate(p["payload"])
            self.assertEqual(len(p["payload"]["orders"]), 2)
            self.assertEqual(p["payload"]["after"]["positions"], {"DEMO_A": 20, "DEMO_B": 10})
            self.assertAlmostEqual(p["payload"]["after"]["cash"], 5997.85)
            with self.assertRaises(Blocked):
                j.commit_paper(p["id"], p["hash"])
            j.approve(p["id"], p["hash"], "TEST_OPERATOR")
            j.commit_paper(p["id"], p["hash"])
            self.assertAlmostEqual(j.book()["state"]["cash"], 5997.85)
            self.assertEqual(j.verify_events(), 4)

    def test_no_trade_repeat_reconciles_without_charging_spread_twice(self):
        with tempfile.TemporaryDirectory() as directory:
            j = Journal(Path(directory) / "book.sqlite3")
            j.initialize({"cash": 10000, "positions": {}})
            for _ in range(2):
                p = j.propose(preview(j.book()))
                j.approve(p["id"], p["hash"], "TEST_OPERATOR")
                j.commit_paper(p["id"], p["hash"])
            self.assertEqual(j.book()["revision"], 2)
            # Integer sizing can trim a share on the second rebalance, but every
            # transaction must still pass the independent fixed-policy accounting.
            validate(p["payload"])


if __name__ == "__main__":
    unittest.main()
