"""Запуск одной пары SimPy-опытов в дочернем процессе без HTTP-зависимостей."""

import json
import sys

from azs.model import Config, simulate


def main() -> None:
    parameters = json.load(sys.stdin.buffer)
    result = simulate(Config(**parameters))
    sys.stdout.buffer.write(json.dumps(result, separators=(",", ":")).encode("utf-8"))


if __name__ == "__main__":
    main()
