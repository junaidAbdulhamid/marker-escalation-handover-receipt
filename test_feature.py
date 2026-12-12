import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from handover import receipt

HERE = Path(__file__).resolve().parent


class TestHandover(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / "fixture.json").read_text())

    def single(self, i=0):
        self.data["routes"] = [self.data["routes"][i]]
        return self.data["routes"][0]

    def statuses(self):
        return [r["status"] for r in receipt(self.data)["routes"][0]["segments"]]

    def cli(self, raw):
        with TemporaryDirectory() as temp:
            p = Path(temp) / "schedule.json"
            p.write_text(raw)
            return subprocess.run([sys.executable, str(HERE / "handover.py"), str(p)],
                                  capture_output=True, text=True, check=False)

    def test_demo(self):
        r = self.cli(json.dumps(self.data))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr, "")
        self.assertEqual(json.loads(r.stdout)["counts"],
                         {"READY": 6, "GAP": 1, "AMBIGUOUS_SLOT": 1, "ACK_REQUIRED": 1})

    def test_exact_cutover(self):
        self.single()
        r = self.cli(json.dumps(self.data))
        self.assertEqual(r.returncode, 0)
        a, b = json.loads(r.stdout)["routes"][0]["segments"]
        self.assertEqual(a["end"], b["start"])
        self.assertEqual((a["owners"], b["owners"]), (["Iris"], ["Kai"]))

    def test_gap_before_first_owner(self):
        route = self.single()
        route["slots"].pop(0)
        self.assertEqual(self.statuses(), ["GAP", "READY"])

    def test_gap_after_last_owner(self):
        route = self.single()
        route["slots"].pop()
        self.assertEqual(self.statuses(), ["READY", "GAP"])

    def test_routes_empty_is_invalid(self):
        self.data["routes"].clear()
        self.assertRaises(ValueError, receipt, self.data)

    def test_no_slots_is_gap(self):
        self.single()["slots"].clear()
        self.assertEqual(self.statuses(), ["GAP"])

    def test_different_owner_ack_is_not_valid(self):
        route = self.single()
        route["acknowledgements"][0]["owner"] = "Ada"
        self.assertEqual(self.statuses(), ["ACK_REQUIRED", "READY"])

    def test_stale_window_needs_ack(self):
        self.single(2)
        self.assertEqual(self.statuses(), ["ACK_REQUIRED"])

    def test_updated_ack_clears_stale_window(self):
        route = self.single(2)
        route["acknowledgements"].append(copy.deepcopy(route["slots"][0]))
        self.assertEqual(self.statuses(), ["READY"])

    def test_duplicate_acks_do_not_create_ambiguity(self):
        route = self.single()
        route["acknowledgements"] *= 2
        self.assertEqual(self.statuses(), ["READY", "READY"])

    def test_duplicate_slots_are_ambiguous(self):
        route = self.single()
        route["slots"].append(copy.deepcopy(route["slots"][0]))
        self.assertEqual(self.statuses(), ["AMBIGUOUS_SLOT", "READY"])

    def test_partial_overlap_preserves_surrounding_ready_segments(self):
        self.single(3)
        self.assertEqual(self.statuses(), ["READY", "AMBIGUOUS_SLOT", "READY"])

    def test_clipping_does_not_change_ack_identity(self):
        self.single()
        self.data["window"]["start"] = "2027-02-01T10:00:00Z"
        self.data["window"]["end"] = "2027-02-01T12:00:00Z"
        self.assertEqual(self.statuses(), ["READY", "READY"])

    def test_outside_slots_ignored_even_if_unacknowledged(self):
        route = self.single()
        route["slots"].append({"start": "2027-02-01T13:00:00Z",
                               "end": "2027-02-01T14:00:00Z", "owner": "Sol"})
        self.assertEqual(self.statuses(), ["READY", "READY"])

    def test_duplicate_route_is_invalid(self):
        self.data["routes"] += self.data["routes"][:1]
        self.assertRaises(ValueError, receipt, self.data)

    def test_nonexistent_calendar_date_is_invalid(self):
        self.data["window"]["start"] = "2027-02-31T09:00:00Z"
        self.assertRaises(ValueError, receipt, self.data)

    def test_reversed_or_empty_interval(self):
        for end in ("2027-02-01T08:00:00Z", "2027-02-01T09:00:00Z"):
            self.data["window"]["end"] = end
            self.assertRaises(ValueError, receipt, self.data)

    def test_wrong_timestamp_format(self):
        self.data["window"]["start"] = "2027-02-01T09:00:00-05:00"
        self.assertRaises(ValueError, receipt, self.data)

    def test_json_duplicate_key_fails_cleanly(self):
        r = self.cli('{"routes":[],"routes":[]}')
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, "")
        self.assertIn("duplicate JSON key", r.stderr)

    def test_json_malformed_fails_cleanly(self):
        r = self.cli("{")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, "")
        self.assertIn("invalid schedule", r.stderr)

    def test_reordered_slots_and_routes_do_not_change_receipt(self):
        expected = receipt(self.data)
        self.data["routes"].reverse()
        for route in self.data["routes"]:
            route["slots"].reverse()
        self.assertEqual(receipt(self.data), expected)


if __name__ == "__main__":
    unittest.main()
