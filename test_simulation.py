import json
import unittest
from pathlib import Path

from calc import аналитика, прогон


DATA = Path(__file__).parent / "data"


class FlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.process = json.loads((DATA / "shgn_process.json").read_text(encoding="utf-8"))

    def simulate(self, changes=None, seed=17, **settings):
        return прогон(self.process, changes or {}, seed, settings)

    def test_reference_batch_cycle_and_shift(self):
        for changes, expected in [({}, 80), ({"setup_min": 8}, 100),
                                  ({"machines": 2, "operators": 2}, 160),
                                  ({"machines": 3, "operators": 3, "setup_min": 8}, 240)]:
            with self.subTest(changes=changes):
                ref = аналитика(self.process, changes)
                result = self.simulate(changes)
                m = result["metrics"]
                self.assertEqual(m["completed_pieces"], expected)
                self.assertEqual(m["deviation_pieces"], expected-80)
                for key in ["output_per_hour", "batch_cycle_min"]:
                    self.assertAlmostEqual(m[key], ref[key], delta=0.01*ref[key])
                self.assertEqual(sum(e["event"] == "exit" and e["time_min"] > result["warmup_min"]
                                     for e in result["events"]), expected)

    def test_empty_shift_and_little_law(self):
        self.assertEqual(self.simulate(warmup_min=0)["metrics"]["completed_pieces"], 79)
        m = self.simulate()["metrics"]
        self.assertAlmostEqual(m["wip_pieces"], m["output_per_hour"]*m["lead_time_min"]/60)
        # Независимый замер по журналу двух смен, включая приходы до окна измерения.
        journal = self.simulate(warmup_min=0, duration_min=960)["events"]
        arrivals = {e["batch"]: e["time_min"] for e in journal if e["event"] == "arrival"}
        times = [e["time_min"] - arrivals[e["batch"]] for e in journal
                 if e["event"] == "exit" and e["time_min"] > 480]
        self.assertEqual(len(times), 80)
        self.assertAlmostEqual(m["lead_time_min"], sum(times)/len(times))
        self.assertEqual(m["resources"]["cnc"]["load_pct"], 100)

    def test_reproducibility_and_observation_intervals(self):
        opts = dict(spread=0.15, buffers={"У2": 1, "У3": 0}, reject_probability=0.05)
        first = self.simulate(**opts)
        self.assertEqual(first, self.simulate(**opts))
        self.assertNotEqual(first["events"], self.simulate(seed=18, **opts)["events"])
        self.assertEqual(first["metrics"], self.simulate(trace=False, **opts)["metrics"])
        json.dumps(first, allow_nan=False)
        for rid, stats in first["metrics"]["resources"].items():
            spans = [s for s in first["chart"] if s["resource_id"] == rid]
            self.assertEqual(spans[0]["start_min"], 480)
            self.assertEqual(spans[-1]["end_min"], 960)
            self.assertTrue(all(a["end_min"] == b["start_min"] for a,b in zip(spans, spans[1:])))
            self.assertAlmostEqual(sum(stats["state_minutes"].values()), 480)

    def test_zero_storage_handoff_of_shared_resource(self):
        m = self.simulate(buffers={"У2": 0})["metrics"]
        self.assertEqual(m["completed_pieces"], 80)
        self.assertEqual(m["batch_cycle_min"], 61.5)

    def test_setup_and_processing_use_same_machine_for_the_entire_batch(self):
        run = self.simulate({"machines": 2, "operators": 2}, warmup_min=0)
        starts = [e for e in run["events"] if e["event"] == "start"]
        assigned = {}
        for event in starts:
            batch, units = event["batch"], event["units"]
            if event["stage_id"] == "У1":
                self.assertEqual(set(units), {"cnc", "setter"})
                self.assertNotIn(batch, assigned)
                assigned[batch] = units["cnc"]
            elif event["stage_id"] == "У2":
                self.assertEqual(set(units), {"cnc", "operator"})
                self.assertEqual(units["cnc"], assigned[batch])
        self.assertEqual(set(assigned.values()), {1, 2})

    def test_blocking_from_slow_control_and_starvation_from_low_supply(self):
        m = self.simulate({"qc_min": 8}, buffers={"У3": 0}, arrival_per_hour=22)["metrics"]
        self.assertGreater(m["resources"]["cnc"]["blocked_pct"], 0)
        low = self.simulate(arrival_per_hour=5)["metrics"]
        self.assertEqual(low["output_per_hour"], 5)
        self.assertGreater(low["resources"]["cnc"]["starved_pct"], 0)

    def test_pause_resume_and_end_boundary(self):
        # Одно изделие поступает в 0, длительность 10. Из-за двух пересекающихся
        # ремонтов работа прервана с 2 по 7 и заканчивается ровно в 15.
        p = {"parameters": {"batch_size": 1, "n": 1, "time": 10},
             "resources": [{"id": "r", "name": "Пост", "quantity_param": "n"}],
             "stages": [{"id": "op", "time_basis": "per_piece", "duration_min_param": "time",
                         "resource_ids": ["r"]}],
             "batch_cycle": {"start_stage_id": "op", "end_stage_id": "op"}}
        failures = [{"resource_id": "r", "at_min": 2, "duration_min": 3},
                    {"resource_id": "r", "at_min": 4, "duration_min": 3}]
        m = прогон(p, {}, 0, {"warmup_min": 0, "duration_min": 15, "arrival_per_hour": 1,
                               "failures": failures})["metrics"]
        self.assertEqual(m["completed_pieces"], 1)
        self.assertEqual(m["batch_cycle_min"], 15)
        self.assertEqual(m["wip_pieces"], 1)
        self.assertEqual(m["resources"]["r"]["busy_min"], 10)
        self.assertEqual(m["resources"]["r"]["available_min"], 10)

    def test_scrap_is_not_replaced_or_counted_as_good_output(self):
        m = self.simulate(reject_probability=1)["metrics"]
        self.assertEqual((m["completed_pieces"], m["rejected_pieces"]), (0, 80))
        self.assertEqual(m["deviation_pieces"], -80)

    def test_no_supply_and_invalid_settings(self):
        m = self.simulate(arrival_per_hour=0)["metrics"]
        self.assertEqual(m["wip_pieces"], 0)
        self.assertIsNone(m["lead_time_min"])
        for opts in ({"spread": -1}, {"buffers": {"У2": -1}}, {"not_a_setting": 1}, {"duration_min": 0}):
            with self.subTest(settings=opts), self.assertRaises(ValueError):
                self.simulate(**opts)
        with self.assertRaises(ValueError):
            self.simulate(seed=None)
