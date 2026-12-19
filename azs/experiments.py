"""Воспроизведение серии парных экспериментов для сайта и отчёта."""

import json
import statistics
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

from .audit import audit
from .exports import print_summary, summary_rows, write_table
from .model import DAY, DAYS, SOURCES, Config, simulate


def paired_statistics(rows):
    """Разность для каждого потока считается до округления."""
    samples = {}
    for row in rows:
        if row["type"] == "all" and row["capacity"] == "detailed":
            samples.setdefault(row["seed"], {})[row["strategy"]] = row
    metrics = {
        "share_pct": lambda r: 100 * r["served"] / r["arrived"],
        "utilization_pct": lambda r: (
            100 * r["busy_ticks"] / (2 * SOURCES * DAY * DAYS * Config.rate)
        ),
        "revenue_mln_rub": lambda r: r["revenue"] / 100_000_000,
        "trips": lambda r: r["trips2"] + r["trips3"],
    }
    for metric, measure in metrics.items():
        critical = [measure(pair["critical"]) for pair in samples.values()]
        periodic = [measure(pair["periodic"]) for pair in samples.values()]
        diff = [a - b for a, b in zip(critical, periodic, strict=True)]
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


def reproduce(root: Path, workers: int = 1):
    """Обновить зафиксированные прогоны для статического сайта и отчёта."""
    docs = root / "docs"
    results = root / "results"
    docs.mkdir(exist_ok=True)
    results.mkdir(exist_ok=True)
    summary = []
    base = Config()
    cases = [base, replace(base, capacity="general")]
    cases.extend(replace(base, seed=base.seed + step) for step in range(1, 10))
    # Порядок опытов в выгрузке не зависит от порядка завершения процессов.
    with ProcessPoolExecutor(max_workers=workers) as pool:
        runs = list(pool.map(simulate, cases))
    for cfg, result in zip(cases, runs, strict=True):
        print(f"Расчёт {cfg.capacity}, seed = {cfg.seed}", flush=True)
        summary.extend(summary_rows(result))
        if cfg.seed == base.seed:
            primary = cfg.capacity == "detailed"
            file, variable = ("data.js", "AZS") if primary else ("general.js", "GENERAL")
            # Обычный JS-файл загружается также с file:// без сервера и fetch.
            data = json.dumps(result, separators=(",", ":"))
            (docs / file).write_text(
                f"window.{variable} = {data};\n", encoding="utf-8", newline="\n"
            )
            if primary:
                audit(result, results)
                write_table(results / "daily.csv", summary_rows(result, daily=True))
            print_summary(result)
    write_table(results / "experiments.csv", summary)
    write_table(results / "comparison.csv", paired_statistics(summary))
