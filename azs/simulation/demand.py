"""Один стохастический поток для обеих стратегий."""

from collections.abc import Iterator
from random import Random

from .config import DAY, DAYS, MINI, SOURCES, STATIONS

Arrival = tuple[int, int, int]  # Номер станции (от 1), индекс марки (от 0), объём (л).


def route(rng: Random, fuel: int) -> int:
    """Сначала выбрать тип станции, затем номер внутри этого типа."""
    if fuel >= 2 or rng.randrange(100) < 50:
        return 1 + rng.randrange(STATIONS)
    return STATIONS + 1 + rng.randrange(MINI)


def demand(seed: int, minutes: int = DAYS * DAY) -> Iterator[list[Arrival]]:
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
