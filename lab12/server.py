"""HTTP-сервер и веб-интерфейс для lab12."""

import json
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .protocol import MentalPokerGame

WEB_DIR = Path(__file__).resolve().parent / "web"
GAME = MentalPokerGame()
GAME_LOCK = threading.Lock()

STATIC_FILES = {
    "/static/style.css": ("style.css", "text/css; charset=utf-8"),
    "/static/app.js": ("app.js", "application/javascript; charset=utf-8"),
}


class RequestHandler(BaseHTTPRequestHandler):
    server_version = "MentalPoker/1.0"

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            self._send(
                200,
                (WEB_DIR / "index.html").read_bytes(),
                "text/html; charset=utf-8",
            )
        elif path in STATIC_FILES:
            filename, content_type = STATIC_FILES[path]
            self._send(200, (WEB_DIR / filename).read_bytes(), content_type)
        elif path == "/api/state":
            with GAME_LOCK:
                self._json(200, GAME.state())
        elif path == "/api/protocol":
            with GAME_LOCK:
                self._json(200, GAME.protocol_state())
        else:
            self._send(404, b"Not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json(400, {"error": "Некорректный JSON."})
            return

        with GAME_LOCK:
            try:
                if path == "/api/new":
                    GAME.new_game(
                        int(payload.get("players", 0)),
                        int(payload.get("deck_size", 0)),
                    )
                elif path == "/api/reveal":
                    GAME.reveal(str(payload.get("stage", "")))
                else:
                    self._send(404, b"Not found", "text/plain; charset=utf-8")
                    return
            except (ValueError, TypeError, RuntimeError) as exc:
                self._json(400, {"error": str(exc)})
                return
            self._json(200, GAME.state())

    def log_message(self, format: str, *args) -> None:
        return


def _make_server(host: str, requested_port: int) -> tuple[ThreadingHTTPServer, int]:
    candidates = [requested_port] + [
        candidate for candidate in range(8000, 8011)
        if candidate != requested_port
    ]
    for candidate in candidates:
        try:
            return ThreadingHTTPServer((host, candidate), RequestHandler), candidate
        except OSError:
            continue
    raise OSError("порты 8000–8010 заняты")


def main() -> None:
    host = "127.0.0.1"
    requested_port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    try:
        server, port = _make_server(host, requested_port)
    except OSError as exc:
        print(f"Не удалось запустить сервер: {exc}")
        return

    url = f"http://{host}:{port}/"
    print(f"Mental Poker запущен: {url}")
    print("Для остановки нажмите Ctrl+C.")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
    finally:
        server.server_close()
