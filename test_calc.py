import json
import unittest
from pathlib import Path

from calc import аналитика


DATA = Path(__file__).parent / "data"


class CapacityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.process = json.loads((DATA / "shgn_process.json").read_text(encoding="utf-8"))
        cls.scenarios = json.loads((DATA / "shgn_scenarios.json").read_text(encoding="utf-8"))["scenarios"]

    def test_reference_scenarios(self):
        expected = {
            "S0": (10, "cnc"),
            "S1": (12.5, "cnc"),
            "S2": (12, "cnc"),
            "S3": (20, "cnc"),
            "S4": (10, "cnc"),
            "S5": (15, "operator"),
            "S6": (30, "storekeeper"),
        }
        self.assertCountEqual([row["code"] for row in self.scenarios], expected.keys())
        for row in self.scenarios:
            with self.subTest(code=row["code"]):
                result = аналитика(self.process, row)
                rate, bottleneck = expected[row["code"]]
                self.assertAlmostEqual(result["output_per_hour"], rate)
                self.assertEqual(result["bottleneck_resource_ids"], [bottleneck])
                self.assertAlmostEqual(result["resources"][bottleneck]["load_pct"], 100)

    def test_resource_work_is_accumulated_across_stages(self):
        resources = аналитика(self.process, {})["resources"]
        expected = {
            "cnc": (6, 10), "operator": (4, 15), "setter": (2, 30),
            "inspector": (1.5, 40), "storekeeper": (2, 30),
        }
        for rid, (minutes, capacity) in expected.items():
            with self.subTest(resource=rid):
                self.assertAlmostEqual(resources[rid]["labor_min_per_piece"], minutes)
                self.assertAlmostEqual(resources[rid]["capacity_per_hour"], capacity)
                self.assertAlmostEqual(resources[rid]["load_pct"], 100 * 10 / capacity)

    def test_batch_size_and_base_preservation(self):
        for size, rate in [(2, 60 / 14), (1, 2.5)]:
            self.assertAlmostEqual(аналитика(self.process, {"batch_size": size})["output_per_hour"], rate)
        self.assertEqual(self.process["parameters"]["batch_size"], 10)

    def test_demand_limits_output(self):
        for demand in (5, 0):
            result = аналитика(self.process, {"demand_per_hour": demand})
            self.assertEqual(result["capacity_per_hour"], 10)
            self.assertEqual(result["output_per_hour"], demand)
            self.assertEqual(result["resources"]["cnc"]["load_pct"], 100 * demand / 10)
            self.assertTrue(result["limited_by_demand"])
            self.assertEqual(result["bottleneck_resource_ids"], [])

    def test_missing_required_resource_stops_output(self):
        result = аналитика(self.process, {"operators": 0})
        self.assertEqual(result["output_per_hour"], 0)
        self.assertEqual(result["bottleneck_resource_ids"], ["operator"])
        self.assertTrue(all(r["load_pct"] is None for r in result["resources"].values()))
        json.dumps(result, allow_nan=False)

    def test_tied_resources(self):
        result = аналитика(self.process, {"qc_min": 6})
        self.assertCountEqual(result["bottleneck_resource_ids"], ["cnc", "inspector"])

    def test_invalid_inputs(self):
        for changes in ({"batch_size": 0}, {"operators": -1}, {"machines": 0.5},
                        {"qc_min": 0}, {"demand_per_hour": -1}, {"unknown": 10}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                аналитика(self.process, changes)

    def test_day_one_reference_metrics(self):
        # Цикл, ВПП, НЗП, выпуск за смену, себестоимость, эффект и окупаемость.
        # У S4 ВПП и НЗП получены из формул: в новой таблице эта строка пропущена.
        expected = {
            "S0": (61.5, 81.5, 13.58, 80, 319.17, 0, None),
            "S1": (49.5, 58.7, 12.23, 100, 281.17, 79567, 0.63),
            "S2": (101.5, 122.5, 24.50, 96, 287.50, 63653, 0.16),
            "S3": (61.5, 54.5, 18.17, 160, 319.17, 318267, 12.57),
            "S4": (61, 81, 13.50, 80, 316.67, 0, None),
            "S5": (61.5, 63.5, 15.88, 120, 319.17, 159133, 25.14),
            "S6": (49.5, 33.5, 16.75, 240, 281.17, 636533, 12.65),
        }
        for scenario in self.scenarios:
            with self.subTest(scenario=scenario["code"]):
                result = аналитика(self.process, scenario)
                cycle, lead, wip, shift, cost, effect, payback = expected[scenario["code"]]
                self.assertAlmostEqual(result["batch_cycle_min"], cycle)
                self.assertAlmostEqual(result["lead_time_min"], lead)
                self.assertEqual(round(result["wip_pieces"], 2), wip)
                self.assertEqual(result["plan_per_shift"], 80)
                self.assertEqual(result["shift_output"], shift)
                self.assertEqual(result["shift_deviation"], shift - 80)
                self.assertAlmostEqual(result["cost_rub_pc"], cost, delta=0.005)
                self.assertAlmostEqual(result["effect_rub_month"], effect, delta=0.5)
                if payback is None:
                    self.assertIsNone(result["payback_month"])
                else:
                    self.assertAlmostEqual(result["payback_month"], payback, delta=0.005)
                json.dumps(result, allow_nan=False)

    def test_monthly_effect_and_investment(self):
        target = self.scenarios[1]
        result = аналитика(self.process, target)
        self.assertAlmostEqual(result["margin_rub_pc"], 218 + 5 / 6)
        self.assertAlmostEqual(result["roi_pct"], 5628.8)
        self.assertIsNone(аналитика(self.process, {})["roi_pct"])
        self.assertEqual(аналитика(self.process, self.scenarios[4])["roi_pct"], -100)
        flat = аналитика(self.process, target["changes"])
        self.assertEqual(flat["effect_rub_month"], result["effect_rub_month"])
        self.assertIsNone(flat["payback_month"])
        self.assertIsNone(flat["roi_pct"])
        with self.assertRaises(ValueError):
            аналитика(self.process, {**target, "investment_rub": -1})

    def test_batch_change_for_demo(self):
        for size, cycle, lead, cost in [(2, 29.5, 41.5, 572.5), (1, 25.5, 27.5, 889.17)]:
            with self.subTest(batch_size=size):
                result = аналитика(self.process, {"batch_size": size})
                self.assertAlmostEqual(result["batch_cycle_min"], cycle)
                self.assertAlmostEqual(result["lead_time_min"], lead)
                self.assertAlmostEqual(result["cost_rub_pc"], cost, delta=0.005)

    def test_idle_line_and_slow_final_stage(self):
        stopped = аналитика(self.process, {"operators": 0})
        for key in ("takt_min", "batch_cycle_min", "lead_time_min", "cost_rub_pc"):
            self.assertIsNone(stopped[key])
        self.assertEqual(stopped["shift_deviation"], -80)
        idle = аналитика(self.process, {"demand_per_hour": 0})
        self.assertIsNone(idle["takt_min"])
        self.assertEqual(idle["batch_cycle_min"], 61.5)
        slow = аналитика(self.process, {"qc_min": 6})
        self.assertEqual(slow["batch_cycle_min"], 84)  # 20 + 4 + 10 × 6

    def test_single_piece_process_without_setup(self):
        process = {
            "parameters": {
                "batch_size": 1, "shift_hours": 8, "workdays_month": 22,
                "blank_rub_pc": 400, "price_rub_pc": 1200, "roi_horizon_months": 36,
            },
            "stages": [], "resources": [],
            "batch_cycle": {"start_stage_id": "В2", "end_stage_id": "В3"},
        }
        route = [
            ("В1", 3, {"picker": 280}),
            ("В2", 12, {"assembler": 320, "bench": 200}),
            ("В3", 8, {"tester": 350, "stand": 600}),
            ("В4", 2, {"packer": 250}),
        ]
        for stage, minutes, rates in route:
            process["parameters"][stage] = minutes
            process["stages"].append({
                "id": stage, "duration_min_param": stage, "time_basis": "per_piece",
                "resource_ids": list(rates),
            })
            for rid, rate in rates.items():
                process["parameters"][rid] = 1
                process["resources"].append({
                    "id": rid, "name": rid, "quantity_param": rid, "rate_rub_per_hour": rate,
                })
        base = аналитика(process, {})
        self.assertEqual(base["batch_cycle_min"], 20)
        self.assertEqual(base["lead_time_min"], 25)
        self.assertAlmostEqual(base["wip_pieces"], 2.08, delta=0.005)
        self.assertEqual(base["cost_rub_pc"], 653)
        self.assertEqual(base["margin_rub_pc"], 547)
        improvement = {"changes": {"assembler": 2, "bench": 2}, "investment_rub": 180000}
        result = аналитика(process, improvement)
        self.assertEqual(result["output_per_hour"], 7.5)
        self.assertEqual(result["effect_rub_month"], 240680)
        self.assertAlmostEqual(result["payback_month"], 0.75, delta=0.005)


if __name__ == "__main__":
    unittest.main()
