"""Параметры модели. Литры, копейки, минуты и тики по 1/rate минуты."""

from dataclasses import dataclass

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
