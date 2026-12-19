"""Сводки без округления денег и генерация воспроизводимого набора для сайта."""

import csv
import json
import statistics
from dataclasses import replace
from pathlib import Path

from .model import DAY, DAYS, Config, simulate


def summarize(strategy, kind="all", day=None):
    """Суммировать счётчики. Доля вычисляется из сумм, а не из долей станций."""
    stations = strategy["stations"]
    days = [
        row
        for station in stations if kind in ("all", station["type"])
        for index, row in enumerate(station["days"], 1) if day in (None, index)
    ]
    totals = {
        key: sum(row[key] for row in days)
        for key in ("arrived", "served", "busy", "shortage", "revenue", "profit")
    }
    totals["litres"] = sum(sum(row["sold"]) for row in days)
    if totals["arrived"]:
        totals["share_pct"] = round(100 * totals["served"] / totals["arrived"], 6)
    else:
        totals["share_pct"] = ""
    # Рейс может обслужить сразу оба типа станций. Считаем его один раз по сети.
    for size in (2, 3):
        totals[f"trips{size}"] = sum(
            t["size"] == size and day in (None, t["minute"] // DAY + 1)
            for t in strategy["trips"]
        ) if kind == "all" else ""
    return totals


def summary_rows(result, *, daily=False):
    cfg = result["config"]
    for key, strategy in result["strategies"].items():
        for day in range(1, DAYS + 1) if daily else (None,):
            for kind in ("azs", "aazs", "all"):
                row = dict(seed=cfg["seed"], capacity=cfg["capacity"], strategy=key, type=kind)
                if daily:
                    row["day"] = day
                yield row | summarize(strategy, kind, day)


def write_table(path, rows):
    rows = iter(rows)
    first = next(rows)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=first, lineterminator="\n")
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(rows)


def paired_statistics(rows):
    """Таблица 6 отчёта. Разность для каждого потока считается до округления."""
    samples = {}
    for row in rows:
        if row["type"] == "all" and row["capacity"] == "detailed":
            samples.setdefault(row["seed"], {})[row["strategy"]] = row
    metrics = {
        "share_pct": lambda r: 100 * r["served"] / r["arrived"],
        "revenue_mln_rub": lambda r: r["revenue"] / 100_000_000,
        "trips": lambda r: r["trips2"] + r["trips3"],
    }
    for metric, measure in metrics.items():
        critical = [measure(pair["critical"]) for pair in samples.values()]
        periodic = [measure(pair["periodic"]) for pair in samples.values()]
        diff = [a - b for a, b in zip(critical, periodic)]
        yield {
            "metric": metric,
            "pairs": len(diff),
            "critical_mean": statistics.mean(critical),
            "periodic_mean": statistics.mean(periodic),
            "difference_mean": statistics.mean(diff),
            "difference_sd": statistics.stdev(diff),
            "difference_min": min(diff),
            "difference_max": max(diff),
        }


def print_summary(result):
    for row in summary_rows(result):
        share = row["served"] / row["arrived"] if row["arrived"] else 0
        name = "По уровню" if row["strategy"] == "critical" else "По времени"
        kind = {"azs": "АЗС", "aazs": "ААЗС", "all": "Сеть"}[row["type"]]
        print(f"{name:10} | {kind:4} | {row['served']} из {row['arrived']} "
              f"({share:.2%}) | {row['revenue']/100:,.2f} руб.")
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


def reproduce(root: Path):
    """Обновить зафиксированные прогоны для статического сайта и отчёта."""
    docs = root / "docs"
    results = root / "results"
    docs.mkdir(exist_ok=True)
    results.mkdir(exist_ok=True)
    summary = []
    base = Config()
    cases = [base, replace(base, capacity="general")]
    cases.extend(replace(base, seed=base.seed + step) for step in range(1, 10))
    for cfg in cases:
        print(f"Расчёт {cfg.capacity}, seed = {cfg.seed}", flush=True)
        result = simulate(cfg)
        summary.extend(summary_rows(result))
        if cfg.seed == base.seed:
            primary = cfg.capacity == "detailed"
            file, variable = ("data.js", "AZS") if primary else ("general.js", "GENERAL")
            # Обычный JS-файл загружается также с file:// без сервера и fetch.
            data = json.dumps(result, separators=(",", ":"))
            (docs / file).write_text(f"window.{variable} = {data};\n", encoding="utf-8", newline="\n")
            if primary:
                write_table(results / "daily.csv", summary_rows(result, daily=True))
            print_summary(result)
    write_table(results / "experiments.csv", summary)
    write_table(results / "comparison.csv", paired_statistics(summary))
