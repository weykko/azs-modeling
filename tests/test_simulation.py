"""Короткие сценарии SimPy с заранее известными моментами событий."""

import unittest

import simpy

from azs.model import Config, Network, Station, traffic


class ServiceTests(unittest.TestCase):
    def test_exact_release_without_queue(self):
        for number, places in ((1, 8), (9, 4)):
            with self.subTest(station=number):
                env = simpy.Environment()
                station = Station(env, number, Config(rate=80))
                for _ in range(places):
                    station.serve(0, 37)
                station.serve(1, 80)
                # 37 л при 80 л/мин дают 37 тиков. SimPy останавливается
                # до событий на правой границе переданного интервала.
                env.run(until=37)
                self.assertEqual(station.places.count, places)
                self.assertEqual(len(station.places.queue), 0)
                env.run(until=38)
                self.assertEqual(station.places.count, 0)
                day = station.days[0]
                self.assertEqual((day.served, day.busy), (places, 1))
                self.assertEqual(day.sold[:2], [places * 37, 0])
                self.assertEqual(day.busy_ticks, places * 37)

    def test_release_before_simultaneous_arrivals(self):
        env = simpy.Environment()
        network = Network(env, Config(rate=100), critical=True)
        # В минуту 1 освобождается только одно место, в 1,01 ещё три.
        batches = [
            [(9, 0, 100)] + [(9, 0, 101)] * 3,
            [(9, 1, 40), (9, 1, 50)],
            [(9, 1, 60)],
        ]
        env.process(traffic(env, [network], batches))
        env.run(until=300)
        day = network.stations[8].days[0]
        self.assertEqual((day.served, day.busy), (6, 1))
        self.assertEqual(day.sold[:2], [403, 100])
        self.assertEqual(day.busy_ticks, 503)

    def test_shortage_does_not_reserve_a_place_or_litres(self):
        env = simpy.Environment()
        station = Station(env, 9, Config())
        station.tanks[0].get(15980)
        station.serve(0, 21)
        self.assertEqual(station.stock[0], 20)
        self.assertEqual(station.places.count, 0)
        station.serve(0, 20)
        env.run(until=100)
        self.assertEqual(station.stock[0], 0)
        day = station.days[0]
        self.assertEqual((day.shortage, day.served, day.busy_ticks), (1, 1, 20))

    def test_sale_and_occupancy_crossing_midnight(self):
        env = simpy.Environment()
        station = Station(env, 1, Config(rate=80))
        env.run(until=1439 * 80)
        station.serve(0, 199)
        env.run(until=1442 * 80)
        first, second = station.days[:2]
        self.assertEqual((first.sold[0], second.sold[0]), (199, 0))
        self.assertEqual((first.busy_ticks, second.busy_ticks), (80, 119))

    def test_occupancy_is_clipped_at_horizon(self):
        env = simpy.Environment()
        station = Station(env, 1, Config(rate=100))
        env.run(until=14399 * 100)
        station.serve(0, 199)
        env.run(until=14400 * 100)
        self.assertEqual(station.days[-1].sold[0], 199)
        self.assertEqual(station.days[-1].busy_ticks, 100)


class SupplyTests(unittest.TestCase):
    def test_threshold_includes_equality_and_accounts_for_pending(self):
        station = Station(simpy.Environment(), 1, Config(threshold=35))
        tank = station.tanks[0]
        tank.get(19499)
        self.assertEqual(station.orders(True), [])
        tank.get(1)  # Остаток ровно 35 % от 30 000 л.
        self.assertEqual(station.orders(True), [[1, 0]] * 3)
        self.assertEqual(station.pending[0], 18000)
        self.assertEqual(station.orders(True), [])
        tank.get(4500)
        self.assertEqual(station.orders(True), [[1, 0]])

    def test_periodic_order_above_threshold(self):
        station = Station(simpy.Environment(), 9, Config(capacity="general"))
        self.assertEqual(station.stock, [24000, 24000, 0, 0])
        station.tanks[0].get(5999)
        self.assertEqual(station.orders(False), [])
        station.tanks[0].get(1)
        self.assertEqual(station.orders(False), [[9, 0]])

    def test_delivery_at_midnight_before_first_customer(self):
        env = simpy.Environment()
        network = Network(env, Config(interval=1440, delay=0), critical=False)
        station = network.stations[0]
        station.tanks[0].get(30000)
        batches = [[] for _ in range(1439)] + [[(1, 0, 20)], [(1, 0, 20)]]
        env.process(traffic(env, [network], batches))
        env.run(until=1441 * 100)
        self.assertEqual([t["minute"] for t in network.trips], [1439, 1439])
        self.assertEqual(station.days[0].shortage, 1)
        self.assertEqual(station.history[24][0], 0)
        self.assertEqual(station.days[1].received[0], 30000)
        self.assertEqual(station.days[1].served, 1)
        self.assertEqual(station.stock[0], 29980)
        self.assertEqual(station.pending[0], 0)

    def test_same_rules_produce_identical_trips_and_stock(self):
        env = simpy.Environment()
        config = Config(interval=1, threshold=100, delay=3, rate=150)
        networks = [Network(env, config, critical=mode) for mode in (True, False)]
        batches = [[(1, 2, 150), (9, 1, 150)] for _ in range(60)]
        env.process(traffic(env, networks, batches))
        env.run(until=60 * config.rate)
        self.assertEqual(networks[0].trips, [{"minute": 39, "size": 2, "loads": [[1, 2], [9, 1]]}])
        self.assertEqual(networks[0].result(), networks[1].result())
