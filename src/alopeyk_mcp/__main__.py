from __future__ import annotations

import argparse

from . import __version__
from .server import build_server

TRANSPORTS = ("stdio", "sse", "streamable-http")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="alopeyk-mcp",
        description=(
            "Self-hostable MCP server for Alopeyk (الوپیک), an Iranian "
            "on-demand delivery & logistics company (On-Demand + Alonomic)."
        ),
    )
    parser.add_argument(
        "--transport",
        choices=TRANSPORTS,
        default="stdio",
        help="MCP transport to use (default: stdio).",
    )
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Bind host for HTTP transports (sse, streamable-http).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Bind port for HTTP transports (default: 8000).",
    )
    parser.add_argument(
        "--log-level",
        default=None,
        help="Override log level (e.g. DEBUG, INFO, WARNING).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"alopeyk-mcp {__version__}",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Build the server and run it with the requested transport."""
    args = _parse_args(argv)

    mcp = build_server()

    if args.host is not None:
        mcp.settings.host = args.host
    if args.port is not None:
        mcp.settings.port = args.port
    if args.log_level is not None:
        mcp.settings.log_level = args.log_level.upper()

    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
