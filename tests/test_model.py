"""Граничные примеры и независимая сверка журналов за десять суток."""

import csv
import json
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import Mock

from azs.exports import summary_rows
from azs.model import SOURCES, Config, Network, Station, demand, dispatch, route, simulate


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
            rng.randrange.side_effect = lambda n: draw if n == 100 else 0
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


class StationTests(unittest.TestCase):
    def test_places_and_service_duration(self):
        for number, places in ((1, 8), (9, 4)):
            station = Station(number, Config())
            station.serve(0, 0, 100)
            for _ in range(places - 1):
                station.serve(0, 0, 101)
            station.serve(0, 0, 20)  # Свободных мест нет.
            station.serve(1, 0, 20)  # Освободилось только первое.
            station.serve(1, 0, 20)
            station.serve(2, 0, 20)
            day = station.days[0]
            self.assertEqual((day.served, day.busy), (places + 2, 2))
            self.assertEqual(day.sold[0], 100 + (places - 1) * 101 + 40)

    def test_no_partial_sale(self):
        station = Station(9, Config())
        station.stock[0] = 20
        station.serve(0, 0, 21)
        self.assertEqual(station.stock[0], 20)
        station.serve(0, 0, 20)
        self.assertEqual(station.stock[0], 0)
        self.assertEqual(station.days[0].shortage, 1)
        self.assertEqual(station.days[0].served, 1)

    def test_threshold_includes_equality_and_accounts_for_pending(self):
        station = Station(1, Config(threshold=35))
        station.stock[0] = 10501
        self.assertEqual(station.orders(True), [])
        station.stock[0] = 10500  # 35 % от 30 000 л, поместятся три секции.
        self.assertEqual(station.orders(True), [[1, 0]] * 3)
        self.assertEqual(station.pending[0], 18000)
        self.assertEqual(station.orders(True), [])
        station.stock[0] = 6000
        self.assertEqual(station.orders(True), [[1, 0]])

    def test_periodic_order_above_threshold(self):
        station = Station(9, Config(capacity="general"))
        self.assertEqual(station.stock, [24000, 24000, 0, 0])
        station.stock[0] -= 5999
        self.assertEqual(station.orders(False), [])
        station.stock[0] -= 1
        self.assertEqual(station.orders(False), [[9, 0]])

    def test_delivery_at_midnight_before_first_customer(self):
        network = Network(Config(interval=1440, delay=0), critical=False)
        station = network.stations[0]
        station.stock[0] = 0
        network.step(1438, [])
        self.assertFalse(network.trips)
        network.step(1439, [(1, 0, 20)])
        self.assertEqual(station.days[0].shortage, 1)
        self.assertEqual(station.pending[0], 30000)
        self.assertEqual(station.history[-1][0], 0)
        network.step(1440, [(1, 0, 20)])
        self.assertEqual(station.days[1].received[0], 30000)
        self.assertEqual(station.days[1].served, 1)
        self.assertEqual(station.stock[0], 29980)
        self.assertEqual(station.pending[0], 0)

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
        root = Path(__file__).resolve().parents[1]
        script = (root / "docs/data.js").read_text(encoding="utf-8")
        snapshot = json.loads(script.removeprefix("window.AZS = ").strip().removesuffix(";"))
        self.assertTrue(snapshot == self.result, "Данные сайта устарели. Выполните python -m azs reproduce")
        with (root / "results/daily.csv").open(encoding="utf-8", newline="") as file:
            daily = list(csv.DictReader(file))
        self.assertEqual(daily, [
            {k: str(v) for k, v in row.items()} for row in summary_rows(self.result, daily=True)
        ])

    def test_dispatch_and_billing_totals(self):
        for key in ("critical", "periodic"):
            rows = [r for r in summary_rows(self.result) if r["strategy"] == key]
            azs, aazs, total = rows
            self.assertEqual(total["trips2"] + total["trips3"],
                             len(self.result["strategies"][key]["trips"]))
            self.assertAlmostEqual(total["share_pct"],
                                   100 * (azs["served"] + aazs["served"]) / total["arrived"], places=5)
            for field in ("revenue", "profit", "litres", "arrived", "busy", "shortage"):
                self.assertEqual(total[field], azs[field] + aazs[field])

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
                for day in station["days"]:
                    self.assertEqual(day["arrived"], day["served"] + day["busy"] + day["shortage"])
                    cash = sum(v * p for v, p in zip(day["sold"], self.result["prices"]))
                    self.assertEqual(day["revenue"], cash)
                    self.assertEqual(day["profit"], 500 * sum(day["sold"]))
                    self.assertTrue(20 * day["served"] <= sum(day["sold"]) <= 199 * day["served"])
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
                    for stored, limit in zip(levels, station["capacity"]):
                        self.assertTrue(0 <= stored <= limit)
                for d, day in enumerate(station["days"]):
                    self.assertEqual(day["received"], receipts[number, d])
                    for fuel in range(4):
                        end = stock[24 * d][fuel] + day["received"][fuel] - day["sold"][fuel]
                        self.assertEqual(stock[24 * (d + 1)][fuel], end)
                self.assertEqual(station["pending"], receipts[number, 10])
                for fuel, limit in enumerate(station["capacity"]):
                    self.assertLessEqual(stock[-1][fuel] + station["pending"][fuel], limit)
