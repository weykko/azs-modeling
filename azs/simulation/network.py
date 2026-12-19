"""Диспетчер, процессы бензовозов и координация сравниваемых сетей."""

from collections.abc import Generator, Iterable, Iterator, Sequence

import simpy

from .config import MINI, STATIONS, Config
from .demand import Arrival
from .station import Station

Process = Generator[simpy.Event, None, None]


def dispatch(minute: int, loads: list[list[int]]) -> Iterator[dict]:
    """Уложить секции всей сети в минимальное число машин без разбиения.

    Четыре секции везут две двойки. Если во всей заявке только одна
    секция, нанимаем двухсекционную машину с одной пустой секцией.
    """
    start = 0
    while start < len(loads):
        remaining = len(loads) - start
        size = 2 if remaining in (1, 2, 4) else 3
        yield {"minute": minute, "size": size, "loads": loads[start : start + size]}
        start += size


class Network:
    """Собственные станции и рейсы одной стратегии в общем виртуальном времени."""

    def __init__(self, env: simpy.Environment, config: Config, critical: bool) -> None:
        self.env = env
        self.config = config
        self.critical = critical
        self.stations = [Station(env, i, config) for i in range(1, STATIONS + MINI + 1)]
        self.trips: list[dict] = []

    def accept(self, minute: int, arrivals: Sequence[Arrival]) -> None:
        """Обработать одновременные заявки в порядке источников."""
        for number, fuel, litres in arrivals:
            self.stations[number - 1].serve(fuel, litres)

        # Внутри минуты меняется лишь занятость мест. Запасы после последней
        # продажи уже равны остаткам на конец минуты до следующей доставки.
        end = minute + 1
        if self.critical or end % self.config.interval == 0:
            loads = []
            for station in self.stations:
                loads.extend(station.orders(self.critical))
            for trip in dispatch(minute, loads):
                self.trips.append(trip)
                self.env.process(self._tanker(trip["loads"]))
        if end % 60 == 0:
            for station in self.stations:
                station.history.append(station.stock)

    def _tanker(self, loads: list[list[int]]) -> Process:
        # Выезд на границе следующей минуты. До неё остаётся одна минута,
        # затем в пути ещё delay минут. Все получатели рейса разгружаются сразу.
        yield self.env.timeout((1 + self.config.delay) * self.config.rate)
        for number, fuel in loads:
            self.stations[number - 1].receive(fuel)

    def result(self) -> dict:
        return {"stations": [s.result() for s in self.stations], "trips": self.trips}


def traffic(
    env: simpy.Environment,
    networks: Sequence[Network],
    batches: Iterable[Sequence[Arrival]],
) -> Process:
    """Подать всем стратегиям один поток по одному пакету на минуту."""
    rate = networks[0].config.rate
    for minute, arrivals in enumerate(batches):
        if minute:
            yield env.timeout(rate)
            # Пропустить уже назначенные на этот же тик выгрузки и отъезды.
            # Это важно в том числе при нулевой задержке доставки.
            yield env.timeout(0)
        for network in networks:
            network.accept(minute, arrivals)
