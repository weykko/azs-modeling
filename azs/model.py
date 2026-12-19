"""Публичный интерфейс парного десятисуточного эксперимента сети АЗС."""

from dataclasses import asdict

import simpy

from .simulation.config import (
    CAPACITY,
    DAY,
    DAYS,
    MARGIN,
    MINI,
    PRICES,
    PUMPS,
    SECTION,
    SOURCES,
    STATIONS,
    Config,
)
from .simulation.demand import demand, route
from .simulation.network import Network, dispatch, traffic
from .simulation.station import Day, Station

__all__ = [
    "CAPACITY",
    "DAY",
    "DAYS",
    "MARGIN",
    "MINI",
    "PRICES",
    "PUMPS",
    "SECTION",
    "SOURCES",
    "STATIONS",
    "Config",
    "Day",
    "Network",
    "Station",
    "demand",
    "dispatch",
    "route",
    "simulate",
    "traffic",
]


_DEFAULT_CONFIG = Config()


def simulate(config: Config = _DEFAULT_CONFIG) -> dict:
    """Сравнить обе стратегии на одних и тех же заявках и общей шкале SimPy."""
    env = simpy.Environment()
    critical = Network(env, config, critical=True)
    periodic = Network(env, config, critical=False)
    env.process(traffic(env, [critical, periodic], demand(config.seed)))
    # Момент окончания не входит в опыт. Назначенные на него и более поздние
    # доставки остаются в пути, продажи учитываются в момент начала заправки.
    env.run(until=DAYS * DAY * config.rate)
    return {
        "config": asdict(config),
        "prices": list(PRICES),
        "strategies": {"critical": critical.result(), "periodic": periodic.result()},
    }
