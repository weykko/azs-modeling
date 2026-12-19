"""Запуск из корня проекта командой python -m azs."""

import argparse
from pathlib import Path

from .experiments import reproduce
from .exports import export_run
from .model import Config


def main():
    parser = argparse.ArgumentParser(description="Сравнение стратегий снабжения сети АЗС")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Рассчитать обе стратегии и сохранить JSON и CSV")
    run.add_argument("--seed", type=int, default=Config.seed, help="Зерно генератора")
    run.add_argument(
        "--threshold", type=int, default=Config.threshold, help="Критический уровень, %%"
    )
    run.add_argument("--interval", type=int, default=Config.interval, help="Период заказа, мин")
    run.add_argument("--delay", type=int, default=Config.delay, help="Время доставки, мин")
    run.add_argument("--rate", type=int, default=Config.rate, help="Скорость заправки, л/мин")
    run.add_argument("--capacity", choices=("detailed", "general"), default=Config.capacity)
    run.add_argument("--out", type=Path, default=Path("out"), help="Каталог результатов")
    view = commands.add_parser("serve", help="Запустить локальный сайт с пересчётом")
    view.add_argument("--port", default=8000, type=int)
    view.add_argument("--open", action="store_true", help="Открыть сайт в браузере")
    series = commands.add_parser(
        "reproduce", help="Обновить данные сайта, суточные сводки и серию опытов"
    )
    series.add_argument(
        "--workers", type=int, default=1, choices=range(1, 12), help="Число параллельных опытов"
    )
    args = parser.parse_args()
    if args.command == "serve":
        if not 0 <= args.port <= 65535:
            parser.error("Номер порта должен быть от 0 до 65535")
        from .server import serve

        serve(args.port, args.open)
    elif args.command == "reproduce":
        print(f"Запущено 11 парных опытов, процессов — {args.workers}", flush=True)
        reproduce(Path(__file__).resolve().parents[1], args.workers)
    else:
        try:
            config = Config(
                seed=args.seed,
                threshold=args.threshold,
                interval=args.interval,
                delay=args.delay,
                capacity=args.capacity,
                rate=args.rate,
            )
        except ValueError as exc:
            parser.error(str(exc))
        export_run(config, args.out)


if __name__ == "__main__":
    main()
