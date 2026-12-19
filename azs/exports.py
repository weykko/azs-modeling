"""Сводки без округления денег и генерация воспроизводимого набора для сайта."""

import csv
import json

from .model import DAY, DAYS, simulate


def summarize(strategy, kind, day, rate):
    """Суммировать счётчики. Доля вычисляется из сумм, а не из долей станций."""
    stations = [s for s in strategy["stations"] if kind in ("all", s["type"])]
    days = [
        row
        for station in stations
        for index, row in enumerate(station["days"], 1)
        if day in (None, index)
    ]
    totals = {
        key: sum(row[key] for row in days)
        for key in ("arrived", "served", "busy", "busy_ticks", "shortage", "revenue", "profit")
    }
    totals["litres"] = sum(sum(row["sold"]) for row in days)
    places = sum(8 if station["type"] == "azs" else 4 for station in stations)
    available = places * rate * DAY * (1 if day else DAYS)
    totals["utilization_pct"] = round(100 * totals["busy_ticks"] / available, 6)
    if totals["arrived"]:
        totals["share_pct"] = round(100 * totals["served"] / totals["arrived"], 6)
    else:
        totals["share_pct"] = ""
    # Рейс может обслужить сразу оба типа станций. Считаем его один раз по сети.
    for size in (2, 3):
        totals[f"trips{size}"] = (
            sum(
                t["size"] == size and day in (None, t["minute"] // DAY + 1)
                for t in strategy["trips"]
            )
            if kind == "all"
            else ""
        )
    return totals


def summary_rows(result, *, daily=False):
    cfg = result["config"]
    for key, strategy in result["strategies"].items():
        for day in range(1, DAYS + 1) if daily else (None,):
            for kind in ("azs", "aazs", "all"):
                row = dict(seed=cfg["seed"], capacity=cfg["capacity"], strategy=key, type=kind)
                if daily:
                    row["day"] = day
                yield row | summarize(strategy, kind, day, cfg["rate"])


def write_table(path, rows):
    rows = iter(rows)
    first = next(rows)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=first, lineterminator="\n")
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(rows)


def print_summary(result):
    for row in summary_rows(result):
        share = row["served"] / row["arrived"] if row["arrived"] else 0
        name = "По уровню" if row["strategy"] == "critical" else "По времени"
        kind = {"azs": "АЗС", "aazs": "ААЗС", "all": "Сеть"}[row["type"]]
        print(
            f"{name:10} | {kind:4} | {row['served']} из {row['arrived']} "
            f"({share:.2%}) | {row['revenue'] / 100:,.2f} руб."
        )
        if row["type"] == "all":
            print(f"Рейсы за 10 дней, 2 / 3 секции — {row['trips2']} / {row['trips3']}")


def export_run(config, folder):
    """Подробный результат и две таблицы произвольного опыта."""
    result = simulate(config)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "simulation.json").write_text(json.dumps(result), encoding="utf-8")
    write_table(folder / "summary.csv", summary_rows(result))
    write_table(folder / "daily.csv", summary_rows(result, daily=True))
    print_summary(result)
