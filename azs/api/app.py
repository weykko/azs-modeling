"""Веб-интерфейс читает готовые опыты и запрашивает новые на том же сервере."""

import logging
import subprocess
import sys
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from .schemas import SimulationParameters, SimulationResult

ROOT = Path(__file__).resolve().parents[2]
SIMULATIONS = "/api/v1/simulations"
MAX_BODY = 1024
TIMEOUT_SECONDS = 120
logger = logging.getLogger(__name__)


def calculate(parameters: SimulationParameters) -> SimulationResult:
    """Отдельный интерпретатор позволяет остановить зависший расчёт по таймауту."""
    process = subprocess.run(
        [sys.executable, "-m", "azs.api.worker"],
        cwd=ROOT,
        input=parameters.model_dump_json().encode("utf-8"),
        stdout=subprocess.PIPE,
        check=True,
        timeout=TIMEOUT_SECONDS,
    )
    return SimulationResult.model_validate_json(process.stdout)


def create_app() -> FastAPI:
    app = FastAPI(
        title="Моделирование сети АЗС",
        description="Десять суток работы 20 станций. Сравнение двух правил поставки на одном потоке заявок.",
        version="1.0.0",
    )
    slot = Lock()

    @app.exception_handler(RequestValidationError)
    async def invalid_parameters(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Не копируем исходное значение в ответ. Например, 1e5000 при разборе
        # станет бесконечностью, которую JSON-кодировщик не сможет записать.
        errors = [{key: error[key] for key in ("loc", "type", "msg")} for error in exc.errors()]
        return JSONResponse({"detail": errors}, status_code=422)

    @app.middleware("http")
    async def validate_headers(request: Request, call_next):
        # Ограничиваем тело до того, как FastAPI начнёт разбирать JSON.
        if request.method == "POST" and request.url.path == SIMULATIONS:
            mime = request.headers.get("content-type", "").split(";")[0].strip().lower()
            if mime != "application/json":
                return JSONResponse({"detail": "Ожидается application/json."}, status_code=415)
            length = request.headers.get("content-length")
            if not length or not length.isdecimal() or "transfer-encoding" in request.headers:
                return JSONResponse({"detail": "Укажите размер запроса."}, status_code=411)
            if len(length) > 10 or int(length) > MAX_BODY:
                return JSONResponse({"detail": "Размер запроса превышает 1 КиБ."}, status_code=413)
        return await call_next(request)

    @app.get("/api/v1/health", summary="Проверить доступность сервера")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(
        SIMULATIONS,
        summary="Сравнить поставки по уровню и по времени",
        responses={
            411: {"description": "Запрос без Content-Length"},
            413: {"description": "Запрос больше 1 КиБ"},
            415: {"description": "Нужен application/json"},
            429: {"description": "Выполняется другой расчёт"},
            500: {"description": "Ошибка модели"},
            504: {"description": "Превышено время расчёта"},
        },
    )
    def simulate(parameters: SimulationParameters) -> SimulationResult:
        """Передайте {} для основного опыта или измените отдельные параметры."""
        # FastAPI выполняет синхронный обработчик в пуле потоков. Веб-интерфейс
        # остаётся доступным, а лишние задания не образуют очередь процессов.
        if not slot.acquire(blocking=False):
            raise HTTPException(
                429, "Уже идёт расчёт. Повторите запрос позже.", headers={"Retry-After": "5"}
            )
        try:
            return calculate(parameters)
        except subprocess.TimeoutExpired as exc:
            raise HTTPException(504, "Расчёт превысил лимит времени.") from exc
        except (OSError, subprocess.CalledProcessError, ValidationError) as exc:
            logger.exception("Ошибка при выполнении модели")
            raise HTTPException(500, "Не удалось получить результат модели.") from exc
        finally:
            slot.release()

    @app.get("/mode.js", include_in_schema=False)
    async def mode() -> Response:
        return Response(
            "window.LOCAL_MODEL = true;",
            media_type="text/javascript",
            headers={"Cache-Control": "no-store"},
        )

    # Последний маршрут ограничивает отдачу файлов каталогом сайта.
    app.mount("/", StaticFiles(directory=ROOT / "docs", html=True), name="site")
    return app
