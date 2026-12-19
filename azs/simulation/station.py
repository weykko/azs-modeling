"""Обслуживание и агент управления запасами одной станции."""

from dataclasses import asdict, dataclass, field

import simpy

from .config import CAPACITY, DAY, DAYS, MARGIN, PRICES, PUMPS, SECTION, STATIONS, Config


@dataclass
class Day:
    """Журнал агента за одни сутки с раздельным учётом причин отказа."""

    arrived: int = 0
    served: int = 0
    busy: int = 0
    shortage: int = 0
    busy_ticks: int = 0
    sold: list[int] = field(default_factory=lambda: [0] * 4)
    received: list[int] = field(default_factory=lambda: [0] * 4)

    def result(self) -> dict:
        revenue = sum(volume * price for volume, price in zip(self.sold, PRICES, strict=True))
        return {**asdict(self), "revenue": revenue, "profit": MARGIN * sum(self.sold)}


class Station:
    """Места у колонок взаимозаменяемы. Станция принимает только полные заявки."""

    def __init__(self, env: simpy.Environment, number: int, config: Config) -> None:
        self.env = env
        self.number = number
        mini = number > STATIONS
        self.capacity = CAPACITY[config.capacity][mini]
        self.tanks = [
            simpy.Container(env, capacity=v, init=v) if v else None for v in self.capacity
        ]
        self.places = simpy.Resource(env, capacity=2 * PUMPS[mini])
        self.day_ticks = config.rate * DAY
        self.pending = [0] * 4
        self.history = [self.stock]
        self.days = [Day() for _ in range(DAYS)]
        self.limits = [v * config.threshold // 100 for v in self.capacity]

    @property
    def stock(self) -> list[int]:
        """Снимок ёмкостей в порядке АИ-92, АИ-95, АИ-98, ДТ."""
        return [tank.level if tank is not None else 0 for tank in self.tanks]

    def serve(self, fuel: int, litres: int) -> None:
        """Принять или отклонить клиента в момент поступления без постановки в очередь."""
        day_index = self.env.now // self.day_ticks
        day = self.days[day_index]
        day.arrived += 1
        if self.places.count == self.places.capacity:
            day.busy += 1
            return
        tank = self.tanks[fuel]
        if tank is None or tank.level < litres:
            day.shortage += 1
            return

        # В этой точке оба ресурса доступны. Между проверкой и захватом нет
        # yield, поэтому даже одновременные клиенты не могут продать один запас дважды.
        place = self.places.request()
        tank.get(litres)
        day.sold[fuel] += litres
        day.served += 1

        # Один литр отпускается за один тик. Единственное следующее событие
        # клиента — освобождение места, отдельный ожидающий процесс не нужен.
        departure = self.env.timeout(litres, value=place)
        departure.callbacks.append(self._depart)

        # Заявка до 199 л длится меньше суток при любой допустимой скорости.
        # В учёт следующего дня переносим только остаток времени, без продажи.
        remaining = (day_index + 1) * self.day_ticks - self.env.now
        day.busy_ticks += min(litres, remaining)
        if litres > remaining and day_index + 1 < DAYS:
            self.days[day_index + 1].busy_ticks += litres - remaining

    def _depart(self, event: simpy.Event) -> None:
        self.places.release(event.value)

    def orders(self, critical: bool) -> list[list[int]]:
        """Зарезервировать максимальное число секций с учётом грузов в пути."""
        loads = []
        for fuel, tank in enumerate(self.tanks):
            if tank is None or (critical and tank.level > self.limits[fuel]):
                continue
            sections = (tank.capacity - tank.level - self.pending[fuel]) // SECTION
            if sections:
                self.pending[fuel] += sections * SECTION
                loads.extend([self.number, fuel] for _ in range(sections))
        return loads

    def receive(self, fuel: int) -> None:
        """Слить одну полную секцию в резервуар, место в котором зарезервировано."""
        tank = self.tanks[fuel]
        if tank is None or self.pending[fuel] < SECTION or tank.level + SECTION > tank.capacity:
            raise RuntimeError(f"Невозможно принять секцию на станции {self.number}, марка {fuel}")
        tank.put(SECTION)
        self.pending[fuel] -= SECTION
        self.days[self.env.now // self.day_ticks].received[fuel] += SECTION

    def result(self) -> dict:
        return {
            "id": self.number,
            "type": "azs" if self.number <= STATIONS else "aazs",
            "capacity": list(self.capacity),
            "days": [day.result() for day in self.days],
            "stock": self.history,
            "pending": self.pending,
        }
