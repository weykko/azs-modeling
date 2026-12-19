"""Граничные примеры и независимая сверка журналов за десять суток."""

import csv
import json
import statistics
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import Mock

from azs.audit import replay
from azs.exports import summary_rows
from azs.model import SOURCES, Config, demand, dispatch, route, simulate

ROOT = Path(__file__).resolve().parents[1]


def csv_rows(name):
    with (ROOT / "results" / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


class DemandTests(unittest.TestCase):
    def test_config_bounds(self):
        Config(seed=0, threshold=1, interval=1, delay=0, rate=1)
        Config(seed=2**31 - 1, threshold=100, interval=1440, delay=1440, rate=500)
        for field, values in {
            "seed": [-1, 2**31, True],
            "threshold": [0, 101, 35.5],
            "interval": [0, 1441],
            "delay": [-1, 1441],
            "rate": [0, 501],
            "capacity": ["unknown"],
        }.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    Config(**{field: value})

    def test_routing_boundary(self):
        for draw in (49, 50):
            rng = Mock()
            rng.randrange.side_effect = lambda n, value=draw: value if n == 100 else 0
            for fuel in range(4):
                station = route(rng, fuel)
                self.assertEqual(station <= 8, fuel >= 2 or draw < 50)

    def test_reproducible_stream(self):
        stream = list(demand(seed=2025, minutes=120))
        self.assertEqual(SOURCES, 56)
        self.assertGreater(max(map(len, stream)), SOURCES)  # Нулевые интервалы.
        self.assertEqual(len(stream), 120)
        self.assertEqual(stream, list(demand(seed=2025, minutes=120)))
        self.assertNotEqual(stream, list(demand(seed=2026, minutes=120)))
        volumes = set()
        for batch in stream:
            for station, fuel, litres in batch:
                self.assertIn(station, range(1, 21))
                self.assertIn(fuel, range(4 if station <= 8 else 2))
                volumes.add(litres)
        self.assertEqual(volumes, set(range(20, 200)))


class DispatchTests(unittest.TestCase):
    def test_whole_sections_in_mixed_trips(self):
        for count, sizes in enumerate(([], [2], [2], [3], [2, 2], [2, 3], [3, 3], [2, 2, 3])):
            loads = [[i + 1, i % 4] for i in range(count)]
            trips = list(dispatch(119, loads.copy()))
            self.assertEqual(sorted(t["size"] for t in trips), sizes)
            self.assertCountEqual([load for t in trips for load in t["loads"]], loads)


class NetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = simulate()

    def test_published_run(self):
        script = (ROOT / "docs/data.js").read_text(encoding="utf-8")
        snapshot = json.loads(script.removeprefix("window.AZS = ").strip().removesuffix(";"))
        self.assertTrue(
            snapshot == self.result, "Данные сайта устарели. Выполните python -m azs reproduce"
        )

        def as_strings(rows):
            return [{k: str(v) for k, v in row.items()} for row in rows]

        self.assertEqual(csv_rows("daily.csv"), as_strings(summary_rows(self.result, daily=True)))
        other = (ROOT / "docs/general.js").read_text(encoding="utf-8")
        general = json.loads(other.removeprefix("window.GENERAL = ").strip().removesuffix(";"))
        self.assertEqual(general["config"], self.result["config"] | {"capacity": "general"})
        experiments = csv_rows("experiments.csv")
        for result in (self.result, general):
            config = result["config"]
            saved = [
                row
                for row in experiments
                if row["seed"] == str(config["seed"]) and row["capacity"] == config["capacity"]
            ]
            self.assertEqual(saved, as_strings(summary_rows(result)))

    def test_published_paired_differences(self):
        # Независимая сверка итоговой статистики по опубликованным строкам опытов.
        pairs = defaultdict(dict)
        for row in csv_rows("experiments.csv"):
            if row["type"] == "all" and row["capacity"] == "detailed":
                pairs[int(row["seed"])][row["strategy"]] = {
                    "share_pct": float(row["share_pct"]),
                    "utilization_pct": float(row["utilization_pct"]),
                    "trips": int(row["trips2"]) + int(row["trips3"]),
                    "revenue_mln_rub": int(row["revenue"]) / 100_000_000,
                }
        self.assertEqual(sorted(pairs), list(range(2025, 2035)))
        stats = csv_rows("comparison.csv")
        self.assertCountEqual([row["metric"] for row in stats], pairs[2025]["critical"])
        for row in stats:
            key = row["metric"]
            delta = [pair["critical"][key] - pair["periodic"][key] for pair in pairs.values()]
            self.assertEqual(int(row["pairs"]), len(delta))
            # Доли и загрузка в experiments.csv округлены до шести знаков.
            self.assertAlmostEqual(float(row["difference_mean"]), statistics.mean(delta), places=5)
            self.assertAlmostEqual(float(row["difference_sd"]), statistics.stdev(delta), places=5)

    def test_independent_occupancy_replay(self):
        checked = [
            {key: str(value) for key, value in row.items()}
            for mode in ("critical", "periodic")
            for row in replay(self.result, mode)
        ]
        self.assertEqual(checked, csv_rows("occupancy.csv"))
        for row in checked:
            self.assertGreater(float(row["rounded_pct"]), float(row["exact_pct"]))

    def test_dispatch_and_billing_totals(self):
        for key in ("critical", "periodic"):
            rows = [r for r in summary_rows(self.result) if r["strategy"] == key]
            azs, aazs, total = rows
            self.assertEqual(
                total["trips2"] + total["trips3"], len(self.result["strategies"][key]["trips"])
            )
            self.assertAlmostEqual(
                total["share_pct"],
                100 * (azs["served"] + aazs["served"]) / total["arrived"],
                places=5,
            )
            for field in ("revenue", "profit", "litres", "arrived", "busy", "shortage"):
                self.assertEqual(total[field], azs[field] + aazs[field])

    def test_pump_utilization(self):
        rate = self.result["config"]["rate"]
        for daily in (True, False):
            for row in summary_rows(self.result, daily=daily):
                stations = self.result["strategies"][row["strategy"]]["stations"]
                kind = row["type"]
                places = {"azs": 64, "aazs": 48, "all": 112}[kind]
                ticks = sum(
                    record["busy_ticks"]
                    for station in stations
                    if kind in ("all", station["type"])
                    for day, record in enumerate(station["days"], 1)
                    if not daily or day == row["day"]
                )
                available = places * rate * (1440 if daily else 14400)
                self.assertEqual(row["utilization_pct"], round(100 * ticks / available, 6))

    def test_paired_demand_and_accounts(self):
        self.assertEqual(self.result["prices"], [6360, 6625, 6850, 6720])
        runs = self.result["strategies"]
        self.assertEqual(set(runs), {"critical", "periodic"})
        for run in runs.values():
            self.assertEqual([s["id"] for s in run["stations"]], list(range(1, 21)))
            for station in run["stations"]:
                mini = station["id"] > 8
                self.assertEqual(station["type"], "aazs" if mini else "azs")
                expected = [16000, 15000, 0, 0] if mini else [30000, 16000, 16000, 30000]
                self.assertEqual(station["capacity"], expected)
                self.assertEqual(len(station["days"]), 10)
                unfinished = 0
                rate = self.result["config"]["rate"]
                places = 4 if mini else 8
                for day in station["days"]:
                    self.assertEqual(day["arrived"], day["served"] + day["busy"] + day["shortage"])
                    cash = sum(
                        v * p for v, p in zip(day["sold"], self.result["prices"], strict=True)
                    )
                    self.assertEqual(day["revenue"], cash)
                    self.assertEqual(day["profit"], 500 * sum(day["sold"]))
                    self.assertTrue(20 * day["served"] <= sum(day["sold"]) <= 199 * day["served"])
                    # Один тик соответствует литру. Разница на границе суток
                    # равна объёму уже оплаченного, ещё не выданного топлива.
                    self.assertTrue(0 <= day["busy_ticks"] <= places * 1440 * rate)
                    unfinished += sum(day["sold"]) - day["busy_ticks"]
                    self.assertTrue(0 <= unfinished <= places * max(0, 199 - rate))
                    if mini:
                        self.assertEqual(day["sold"][2:], [0, 0])

        def arrivals(run):
            return [[d["arrived"] for d in s["days"]] for s in run["stations"]]

        self.assertEqual(arrivals(runs["critical"]), arrivals(runs["periodic"]))

    def test_receipts_and_stock_balance(self):
        config = self.result["config"]
        for strategy, run in self.result["strategies"].items():
            # Восстанавливаем приходы только по выездам, включая заказы перед полуночью.
            receipts = defaultdict(lambda: [0, 0, 0, 0])
            for trip in run["trips"]:
                self.assertIn(trip["size"], (2, 3))
                self.assertTrue(1 <= len(trip["loads"]) <= trip["size"])
                self.assertTrue(0 <= trip["minute"] < 14400)
                if strategy == "periodic":
                    self.assertEqual((trip["minute"] + 1) % config["interval"], 0)
                day = (trip["minute"] + 1 + config["delay"]) // 1440
                for number, fuel in trip["loads"]:
                    self.assertIn(number, range(1, 21))
                    self.assertIn(fuel, range(4 if number <= 8 else 2))
                    receipts[number, day][fuel] += 6000

            for station in run["stations"]:
                number = station["id"]
                stock = station["stock"]
                self.assertEqual(len(stock), 241)
                self.assertEqual(stock[0], station["capacity"])
                for levels in stock:
                    self.assertEqual(len(levels), 4)
                    for stored, limit in zip(levels, station["capacity"], strict=True):
                        self.assertTrue(0 <= stored <= limit)
                for d, day in enumerate(station["days"]):
                    self.assertEqual(day["received"], receipts[number, d])
                    for fuel in range(4):
                        end = stock[24 * d][fuel] + day["received"][fuel] - day["sold"][fuel]
                        self.assertEqual(stock[24 * (d + 1)][fuel], end)
                self.assertEqual(station["pending"], receipts[number, 10])
                for fuel, limit in enumerate(station["capacity"]):
                    self.assertLessEqual(stock[-1][fuel] + station["pending"][fuel], limit)
