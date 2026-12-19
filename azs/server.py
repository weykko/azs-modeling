"""Запуск локального приложения FastAPI через Uvicorn."""

import socket
import webbrowser

import uvicorn

from .api.app import create_app

app = create_app()


def serve(port: int, open_browser: bool = False) -> None:
    """Порт 0 позволяет ОС выбрать свободный порт без гонки при повторном bind."""
    with socket.create_server(("127.0.0.1", port)) as listener:
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/"
        print(f"Откройте {url}   Остановка — Ctrl+C", flush=True)
        if open_browser:
            webbrowser.open(url)
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        try:
            server.run(sockets=[listener])
        except KeyboardInterrupt:
            pass
