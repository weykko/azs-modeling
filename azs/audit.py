"""Независимая проверка таблицы загрузки из отчёта без календаря SimPy."""

from collections import defaultdict
from pathlib import Path

from .exports import write_table
from .model import DAY, DAYS, PUMPS, SECTION, STATIONS, demand


def replay(result: dict, strategy: str) -> list[dict]:
    """Восстановить обслуживание из исходного спроса и фактических рейсов.

    Время следующего клиента всегда целое. Место, освободившееся между двумя
    минутами, доступно для него и при округлении вверх. Сравниваем оба способа
    подсчёта времени занятости при одной последовательности решений.
    """
    cfg = result["config"]
    rate = cfg["rate"]
    network = result["strategies"][strategy]
    stations = network["stations"]
    stock = [s["capacity"].copy() for s in stations]
    free_at = [[0] * (2 * PUMPS[s["id"] > STATIONS]) for s in stations]
    exact = [[0] * DAYS for _ in stations]
    rounded = [[0] * DAYS for _ in stations]
    served = [[0] * DAYS for _ in stations]
    deliveries = defaultdict(list)
    for trip in network["trips"]:
        deliveries[trip["minute"] + 1 + cfg["delay"]].extend(trip["loads"])

    for minute, arrivals in enumerate(demand(cfg["seed"])):
        day = minute // DAY
        for number, fuel in deliveries.get(minute, ()):
            stock[number - 1][fuel] += SECTION

        for number, fuel, litres in arrivals:
            i = number - 1
            places = free_at[i]
            first = min(places)
            if first > minute or stock[i][fuel] < litres:
                continue
            served[i][day] += 1
            stock[i][fuel] -= litres
            duration = (litres + rate - 1) // rate
            places[places.index(first)] = minute + duration
            remaining = ((day + 1) * DAY - minute) * rate
            for target, ticks in ((exact, litres), (rounded, duration * rate)):
                target[i][day] += min(remaining, ticks)
                if day + 1 < DAYS:
                    target[i][day + 1] += max(0, ticks - remaining)

        if minute % 60 == 59:
            for i, station in enumerate(stations):
                if stock[i] != station["stock"][minute // 60 + 1]:
                    raise ValueError(f"Различаются остатки, станция {i + 1}, минута {minute}")

    for i, station in enumerate(stations):
        if served[i] != [d["served"] for d in station["days"]] or exact[i] != [
            d["busy_ticks"] for d in station["days"]
        ]:
            raise ValueError(f"Расхождение с журналом SimPy на станции {i + 1}")

    rows = []
    for kind in ("azs", "aazs", "all"):
        indexes = [i for i, s in enumerate(stations) if kind in ("all", s["type"])]
        places = sum(len(free_at[i]) for i in indexes)
        available = places * DAYS * DAY * rate
        active = sum(sum(exact[i]) for i in indexes)
        upper = sum(sum(rounded[i]) for i in indexes)
        rows.append(
            dict(
                strategy=strategy,
                type=kind,
                places=places,
                busy_minutes=active / rate,
                exact_pct=100 * active / available,
                rounded_pct=100 * upper / available,
                excess_pp=100 * (upper - active) / available,
            )
        )
    return rows


def audit(result: dict, folder: Path):
    write_table(
        folder / "occupancy.csv",
        (row for key in result["strategies"] for row in replay(result, key)),
    )
