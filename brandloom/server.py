"""Zero-dependency local HTTP server for BrandLoom.

Binds only to 127.0.0.1, serves the static SPA from ``web/`` and exposes four
small JSON endpoints. No external requests are made by the server.
"""

from __future__ import annotations

import json
import mimetypes
import sys
import threading
import traceback
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .engine import ValidationError, generate_brand
from .exporter import build_zip
from .presets import LIMITS, VERSION, public_meta

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = (ROOT / "web").resolve()
HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_BODY = 64 * 1024

_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml; charset=utf-8",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
}

_CSP = (
    "default-src 'self'; "
    "img-src 'self' data: blob:; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; "
    "connect-src 'self'; "
    "font-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


class RequestProblem(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class BrandLoomHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    quiet = False


class BrandLoomHandler(BaseHTTPRequestHandler):
    server_version = f"BrandLoom/{VERSION}"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    server: BrandLoomHTTPServer

    # -- plumbing -----------------------------------------------------------

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003 - stdlib API
        if getattr(self.server, "quiet", False):
            return
        sys.stderr.write("[BrandLoom] %s - %s\n" % (self.address_string(), fmt % args))

    def _send(
        self,
        status: int,
        body: bytes,
        content_type: str,
        *,
        head_only: bool = False,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", _CSP)
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)
        self.end_headers()
        if not head_only:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _send_json(self, status: int, payload: Any, *, head_only: bool = False) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send(
            status,
            body,
            "application/json; charset=utf-8",
            head_only=head_only,
            extra_headers={"Cache-Control": "no-store"},
        )

    def _send_text(self, status: int, message: str, *, head_only: bool = False) -> None:
        self._send(
            status,
            (message + "\n").encode("utf-8"),
            "text/plain; charset=utf-8",
            head_only=head_only,
            extra_headers={"Cache-Control": "no-store"},
        )

    def _api_error(self, status: int, code: str, message: str) -> None:
        self._send_json(status, {"error": {"code": code, "message": message}})

    # -- GET / HEAD ---------------------------------------------------------

    def do_GET(self) -> None:  # noqa: N802 - stdlib API
        self._handle_get(head_only=False)

    def do_HEAD(self) -> None:  # noqa: N802 - stdlib API
        self._handle_get(head_only=True)

    def _handle_get(self, *, head_only: bool) -> None:
        path = urllib.parse.urlsplit(self.path).path
        try:
            decoded = urllib.parse.unquote(path, errors="strict")
        except UnicodeError:
            self._send_text(400, "Bad request", head_only=head_only)
            return
        if "\x00" in decoded or "\\" in decoded:
            self._send_text(404, "Not found", head_only=head_only)
            return

        if decoded == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "name": "BrandLoom",
                    "version": VERSION,
                    "localOnly": True,
                    "limits": LIMITS,
                },
                head_only=head_only,
            )
            return
        if decoded == "/api/meta":
            self._send_json(HTTPStatus.OK, public_meta(), head_only=head_only)
            return
        if decoded.startswith("/api/"):
            self._api_error(HTTPStatus.NOT_FOUND, "not_found", "接口不存在。")
            return

        relative = "index.html" if decoded in ("", "/") else decoded.lstrip("/")
        try:
            candidate = (WEB_DIR / relative).resolve()
            candidate.relative_to(WEB_DIR)
        except (ValueError, OSError):
            self._send_text(HTTPStatus.NOT_FOUND, "Not found", head_only=head_only)
            return
        if not candidate.is_file():
            self._send_text(HTTPStatus.NOT_FOUND, "Not found", head_only=head_only)
            return
        try:
            data = candidate.read_bytes()
        except OSError:
            self._send_text(HTTPStatus.NOT_FOUND, "Not found", head_only=head_only)
            return
        content_type = _CONTENT_TYPES.get(candidate.suffix.lower())
        if content_type is None:
            guessed = mimetypes.guess_type(candidate.name)[0]
            content_type = guessed or "application/octet-stream"
        self._send(
            HTTPStatus.OK,
            data,
            content_type,
            head_only=head_only,
            extra_headers={"Cache-Control": "no-cache"},
        )

    # -- POST ---------------------------------------------------------------

    def do_POST(self) -> None:  # noqa: N802 - stdlib API
        path = urllib.parse.urlsplit(self.path).path
        if path not in ("/api/generate", "/api/export"):
            self._api_error(HTTPStatus.NOT_FOUND, "not_found", "接口不存在。")
            return
        try:
            payload = self._read_json()
        except RequestProblem as problem:
            self._api_error(problem.status, "invalid_request", problem.message)
            return
        try:
            if path == "/api/generate":
                self._send_json(HTTPStatus.OK, generate_brand(payload))
                return
            brand = generate_brand(payload)
            archive = build_zip(brand)
            filename = brand["brand"]["zipName"]
            self._send(
                HTTPStatus.OK,
                archive,
                "application/zip",
                extra_headers={
                    "Content-Disposition": f'attachment; filename="{filename}"',
                    "Cache-Control": "no-store",
                },
            )
        except ValidationError as error:
            self._api_error(HTTPStatus.BAD_REQUEST, "validation_error", str(error))
        except Exception:  # pragma: no cover - last-resort guard
            traceback.print_exc()
            self._api_error(HTTPStatus.INTERNAL_SERVER_ERROR, "server_error", "生成时出现内部错误，请重试。")

    def _read_json(self) -> Any:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise RequestProblem(HTTPStatus.LENGTH_REQUIRED, "缺少 Content-Length。")
        try:
            length = int(raw_length)
        except (TypeError, ValueError):
            raise RequestProblem(HTTPStatus.BAD_REQUEST, "Content-Length 格式不正确。")
        if length <= 0:
            raise RequestProblem(HTTPStatus.BAD_REQUEST, "请求体不能为空。")
        if length > MAX_BODY:
            raise RequestProblem(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "请求体过大。")
        content_type = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if content_type != "application/json":
            raise RequestProblem(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "请使用 application/json 发送请求。")
        data = self.rfile.read(length)
        if len(data) != length:
            raise RequestProblem(HTTPStatus.BAD_REQUEST, "请求体读取不完整。")
        try:
            return json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise RequestProblem(HTTPStatus.BAD_REQUEST, "请求体不是合法的 JSON。")

    def do_PUT(self) -> None:  # noqa: N802 - stdlib API
        self._api_error(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed", "仅支持 GET 与 POST。")

    do_DELETE = do_PATCH = do_PUT


def create_server(port: int = DEFAULT_PORT, *, quiet: bool = False) -> BrandLoomHTTPServer:
    """Create a local-only server. Pass port 0 to choose a free ephemeral port."""

    server = BrandLoomHTTPServer((HOST, int(port)), BrandLoomHandler)
    server.quiet = quiet
    return server


def serve(port: int = DEFAULT_PORT, *, open_browser: bool = False, quiet: bool = False) -> int:
    """Run until interrupted. Returns a process exit code."""

    try:
        server = create_server(port, quiet=quiet)
    except OSError as error:
        print(
            f"无法在 127.0.0.1:{port} 启动 BrandLoom：{error}\n"
            f"端口可能已被占用。请尝试 `python -m brandloom --port {port + 1}`。",
            file=sys.stderr,
        )
        return 1
    actual_port = server.server_address[1]
    url = f"http://{HOST}:{actual_port}/"
    print("")
    print("  BrandLoom · 本地品牌视觉生成工作台")
    print("  ─────────────────────────────────────")
    print(f"  打开：{url}")
    print("  所有生成都在本机完成。按 Ctrl+C 结束服务。")
    print("")
    if open_browser:
        timer = threading.Timer(0.45, lambda: webbrowser.open(url))
        timer.daemon = True
        timer.start()
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("\n已停止 BrandLoom。")
    finally:
        server.server_close()
    return 0
