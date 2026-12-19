"""Контракт HTTP API. Единицы измерения указаны в схеме OpenAPI."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from azs.model import DAY, DAYS, Config


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


DEFAULTS = Config()


class SimulationParameters(Schema):
    """Один набор параметров для сравнения двух стратегий на общем потоке заявок."""

    seed: int = Field(DEFAULTS.seed, ge=0, le=2**31 - 1, description="Зерно генератора")
    threshold: int = Field(DEFAULTS.threshold, ge=1, le=100, description="Порог заказа, %")
    interval: int = Field(DEFAULTS.interval, ge=1, le=DAY, description="Период заказа, мин")
    delay: int = Field(DEFAULTS.delay, ge=0, le=DAY, description="Время доставки, мин")
    capacity: Literal["detailed", "general"] = Field(
        DEFAULTS.capacity, description="Ёмкости по маркам или общие по типу станции"
    )
    rate: int = Field(DEFAULTS.rate, ge=1, le=500, description="Скорость заправки, л/мин")


Count = Annotated[int, Field(ge=0)]
FuelVector = Annotated[
    list[Count],
    Field(min_length=4, max_length=4, description="Порядок марок — АИ-92, АИ-95, АИ-98, ДТ"),
]
StationId = Annotated[int, Field(ge=1, le=20)]


class DailyStats(Schema):
    """Отказы разделены на занятые места (busy) и нехватку топлива (shortage)."""

    arrived: Count
    served: Count
    busy: Count
    shortage: Count
    busy_ticks: Count = Field(description="Суммарная занятость мест в тиках по 1/rate мин")
    sold: FuelVector
    received: FuelVector
    revenue: Count = Field(description="Выручка, коп.")
    profit: Count = Field(description="Условная валовая прибыль, коп.")


class Station(Schema):
    """Объёмы резервуаров, поставок, продаж и остатков измеряются в литрах."""

    id: StationId
    type: Literal["azs", "aazs"]
    capacity: FuelVector
    days: list[DailyStats] = Field(min_length=DAYS, max_length=DAYS)
    stock: list[FuelVector] = Field(
        min_length=DAYS * 24 + 1,
        max_length=DAYS * 24 + 1,
        description="Начальные запасы и почасовые остатки до приёмки новых доставок",
    )
    pending: FuelVector


class Trip(Schema):
    """Каждая загруженная секция содержит 6 000 л одной марки для одной станции."""

    minute: int = Field(ge=0, lt=DAY * DAYS, description="Индекс минуты заказа, начиная с нуля")
    size: Literal[2, 3]
    loads: list[tuple[StationId, Annotated[int, Field(ge=0, le=3)]]] = Field(
        min_length=1, max_length=3, description="Пары [номер станции, индекс марки от 0 до 3]"
    )


class Network(Schema):
    stations: list[Station] = Field(min_length=20, max_length=20)
    trips: list[Trip]


class Strategies(Schema):
    critical: Network
    periodic: Network


class SimulationResult(Schema):
    config: SimulationParameters
    prices: FuelVector = Field(description="Цены в копейках за литр по маркам")
    strategies: Strategies
