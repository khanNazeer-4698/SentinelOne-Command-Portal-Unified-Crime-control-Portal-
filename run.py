"""Main entry point to start the Unified Police, Crime & Verification Command Dashboard."""

from __future__ import annotations

import os
from pathlib import Path
import webbrowser
from threading import Timer

from src.web.app import create_app


def main() -> None:
    db_file = Path(__file__).parent / "data" / "command_center.db"
    app = create_app(db_path=db_file, seed_demo=True)

    host = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
    port = int(os.environ.get("DASHBOARD_PORT", "5000"))
    url = f"http://{host}:{port}"

    print("=" * 64)
    print("  SentinelOne — Unified Police & Verification Command Dashboard")
    print(f"  Running on: {url}")
    print(f"  Database  : {db_file}")
    print("=" * 64)

    if os.environ.get("OPEN_BROWSER", "1") == "1":
        Timer(1.0, lambda: webbrowser.open(url)).start()

    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
