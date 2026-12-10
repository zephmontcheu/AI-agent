"""Local HTTP launcher for the RAG SC26 Learning Dashboard."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser


class ReusableHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


class QuietStaticHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Serve the local RAG SC26 learning dashboard over 127.0.0.1."
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8765,
        help="TCP port on 127.0.0.1 (default: 8765)",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not open a web browser automatically",
    )
    args = parser.parse_args(argv)

    dashboard_dir = Path(__file__).resolve().parent
    handler = partial(QuietStaticHandler, directory=str(dashboard_dir))
    server = ReusableHTTPServer(("127.0.0.1", args.port), handler)
    url = f"http://127.0.0.1:{server.server_address[1]}/index.html"
    print(f"Serving RAG SC26 dashboard from {dashboard_dir} at {url}", flush=True)

    if not args.no_open:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down dashboard server.", flush=True)
    finally:
        server.server_close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
