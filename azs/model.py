"""Парный десятисуточный эксперимент для сети из двадцати заправок.

Векторы топлива везде имеют один порядок: АИ-92, АИ-95, АИ-98, ДТ.
Время измеряется в минутах, объём в литрах, деньги в копейках.
"""

from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from heapq import heapreplace
from random import Random


DAYS = 10
DAY = 24 * 60
STATIONS = 8
MINI = 12
PUMPS = (4, 2)
SOURCES = STATIONS * PUMPS[0] + MINI * PUMPS[1]
PRICES = (6360, 6625, 6850, 6720)
MARGIN = 500  # Сценарная разница между ценой продажи и закупки за литр
SECTION = 6000
CAPACITY = {
    "detailed": ((30000, 16000, 16000, 30000), (16000, 15000, 0, 0)),
    "general": ((42000, 42000, 42000, 42000), (24000, 24000, 0, 0)),
}


@dataclass(frozen=True)
class Config:
    """Настройки одного опыта. Обе стратегии получают один и тот же спрос."""

    seed: int = 2025
    threshold: int = 35
    interval: int = 120
    delay: int = 30
    capacity: str = "detailed"
    rate: int = 100

    def __post_init__(self) -> None:
        for value, low, high, title in (
            (self.seed, 0, 2**31 - 1, "Зерно генератора"),
            (self.threshold, 1, 100, "Порог заказа, %"),
            (self.interval, 1, DAY, "Интервал заказа, мин"),
            (self.delay, 0, DAY, "Время доставки, мин"),
            (self.rate, 1, 500, "Скорость заправки, л/мин"),
        ):
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"{title} — целое число от {low} до {high}")
        if self.capacity not in ("detailed", "general"):
            raise ValueError("Вариант ёмкостей должен быть detailed или general")


def route(rng: Random, fuel: int) -> int:
    """Сначала выбрать тип станции, затем номер внутри этого типа."""
    if fuel >= 2 or rng.randrange(100) < 50:
        return 1 + rng.randrange(STATIONS)
    return STATIONS + 1 + rng.randrange(MINI)


def demand(seed: int, minutes: int = DAYS * DAY) -> Iterator[list[tuple[int, int, int]]]:
    """Заявки за каждую минуту в порядке поступления (номер, марка, литры).

    У каждого источника свой момент следующего прихода. Источник создаёт
    нагрузку для всей сети, конечную станцию определяет правило маршрутизации.
    """
    rng = Random(seed)
    clocks = [rng.randrange(3) for _ in range(SOURCES)]
    for minute in range(minutes):
        arrivals = []
        for source, due in enumerate(clocks):
            # Random(3) может дать 0, тогда у того же источника в эту минуту
            # появится ещё одна заявка. При совпадении времён важен номер ТРК.
            while due == minute:
                litres = rng.randrange(180) + 20
                fuel = rng.randrange(4)
                arrivals.append((route(rng, fuel), fuel, litres))
                due += rng.randrange(3)
            clocks[source] = due
        yield arrivals


@dataclass
class Day:
    """Журнал агента за одни сутки с раздельным учётом причин отказа."""

    arrived: int = 0
    served: int = 0
    busy: int = 0
    shortage: int = 0
    sold: list[int] = field(default_factory=lambda: [0] * 4)
    received: list[int] = field(default_factory=lambda: [0] * 4)

    def result(self) -> dict:
        revenue = sum(volume * price for volume, price in zip(self.sold, PRICES))
        return {**asdict(self), "revenue": revenue, "profit": MARGIN * sum(self.sold)}


class Station:
    """Станция и её менеджер. Места у колонок взаимозаменяемы."""

    def __init__(self, number: int, config: Config) -> None:
        self.number = number
        mini = number > STATIONS
        self.capacity = CAPACITY[config.capacity][mini]
        self.rate = config.rate
        self.stock = list(self.capacity)
        self.pending = [0] * 4
        self.history = [self.stock.copy()]
        self.days = [Day() for _ in range(DAYS)]
        # Для целочисленных остатков точное условие уровня получается
        # округлением порога в литрах вниз.
        self.limits = [v * config.threshold // 100 for v in self.capacity]
        # Моменты освобождения двух мест на каждой ТРК. Вершина кучи —
        # ближайшее освобождение, в том числе при длительной заправке.
        self.free_at = [0] * (2 * PUMPS[mini])

    def serve(self, minute: int, fuel: int, litres: int) -> None:
        day = self.days[minute // DAY]
        day.arrived += 1
        if self.free_at[0] > minute:
            day.busy += 1
        elif self.stock[fuel] < litres:
            day.shortage += 1
        else:
            duration = (litres + self.rate - 1) // self.rate
            heapreplace(self.free_at, minute + duration)
            self.stock[fuel] -= litres
            day.sold[fuel] += litres
            day.served += 1

    def orders(self, critical: bool) -> list[list[int]]:
        """Зарезервировать место под целые секции, уже учитывая грузы в пути."""
        loads = []
        for fuel, capacity in enumerate(self.capacity):
            level = self.stock[fuel]
            if not capacity or (critical and level > self.limits[fuel]):
                continue
            sections = (capacity - level - self.pending[fuel]) // SECTION
            if sections:
                self.pending[fuel] += sections * SECTION
                loads.extend([self.number, fuel] for _ in range(sections))
        return loads

    def receive(self, minute: int, fuel: int) -> None:
        """Выгрузить одну секцию целиком на одной станции."""
        self.pending[fuel] -= SECTION
        self.stock[fuel] += SECTION
        self.days[minute // DAY].received[fuel] += SECTION

    def result(self) -> dict:
        return {
            "id": self.number,
            "type": "azs" if self.number <= STATIONS else "aazs",
            "capacity": list(self.capacity),
            "days": [day.result() for day in self.days],
            "stock": self.history,
            "pending": self.pending,
        }


def dispatch(minute: int, loads: list[list[int]]) -> Iterator[dict]:
    """Уложить секции всей сети в минимальное число машин без разбиения.

    Четыре секции везут две двойки. Если во всей заявке только одна
    секция, нанимаем двухсекционную машину с одной пустой секцией.
    """
    start = 0
    while start < len(loads):
        remaining = len(loads) - start
        size = 2 if remaining in (1, 2, 4) else 3
        yield {"minute": minute, "size": size, "loads": loads[start:start + size]}
        start += size


class Network:
    """Отдельное состояние сети и календарь доставок одной стратегии."""

    def __init__(self, config: Config, critical: bool) -> None:
        self.config = config
        self.critical = critical
        self.stations = [Station(i, config) for i in range(1, STATIONS + MINI + 1)]
        self.trips = []
        self.deliveries: dict[int, list[list[int]]] = {}

    def step(self, minute: int, arrivals: list[tuple[int, int, int]]) -> None:
        for number, fuel in self.deliveries.pop(minute, ()):
            self.stations[number - 1].receive(minute, fuel)
        for number, fuel, litres in arrivals:
            self.stations[number - 1].serve(minute, fuel, litres)

        # Заявки оформляются в конце минуты. Даже при нулевом времени
        # в пути новый запас впервые доступен клиентам следующей минуты.
        end = minute + 1
        if self.critical or end % self.config.interval == 0:
            loads = []
            for station in self.stations:
                loads.extend(station.orders(self.critical))
            if loads:
                self.trips.extend(dispatch(minute, loads))
                self.deliveries[end + self.config.delay] = loads
        if end % 60 == 0:
            for station in self.stations:
                station.history.append(station.stock.copy())

    def result(self) -> dict:
        return {"stations": [s.result() for s in self.stations], "trips": self.trips}


def simulate(config: Config = Config()) -> dict:
    """Выполнить обе стратегии для одного потока прибытий и вернуть результаты."""
    critical = Network(config, critical=True)
    periodic = Network(config, critical=False)
    for minute, arrivals in enumerate(demand(config.seed)):
        critical.step(minute, arrivals)
        periodic.step(minute, arrivals)
    return {
        "config": asdict(config),
        "prices": list(PRICES),
        "strategies": {"critical": critical.result(), "periodic": periodic.result()},
    }
