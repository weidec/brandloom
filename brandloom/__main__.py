"""CLI entry point: ``python -m brandloom``."""

from __future__ import annotations

import argparse

from .presets import APP_NAME, VERSION
from .server import DEFAULT_PORT, serve


def _port(value: str) -> int:
    try:
        port = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("端口必须是整数") from error
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("端口范围是 1–65535")
    return port


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m brandloom",
        description="BrandLoom — 本地品牌视觉生成工作台（仅绑定 127.0.0.1）",
    )
    parser.add_argument("--port", type=_port, default=DEFAULT_PORT, help=f"监听端口（默认 {DEFAULT_PORT}）")
    parser.add_argument("--open", action="store_true", help="启动后自动在默认浏览器打开工作台")
    parser.add_argument("--quiet", action="store_true", help="不打印逐条 HTTP 请求日志")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {VERSION}")
    args = parser.parse_args(argv)
    return serve(args.port, open_browser=args.open, quiet=args.quiet)


if __name__ == "__main__":
    raise SystemExit(main())
