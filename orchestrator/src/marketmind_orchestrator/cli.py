"""One local launch command, with no inference or OAuth on import."""

import argparse
from pathlib import Path
import os


def main():
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "headless":
        from .proposal_pipeline.cli import main as headless_main

        return headless_main(sys.argv[2:])
    parser = argparse.ArgumentParser(prog="marketmind-orchestrator")
    parser.add_argument("command", choices=["app", "monitor-worker"])
    parser.add_argument("--port", type=int)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--once", action="store_true")
    modes.add_argument("--daemon", action="store_true")
    args = parser.parse_args()
    from .config import load_settings
    from .runtime.application import Application
    from .ui.app import create_app
    import uvicorn

    settings = load_settings(env_file=Path.cwd() / ".env")
    from dotenv import dotenv_values

    explicit = {
        key
        for key, value in (
            dotenv_values(Path.cwd() / ".env") | dict(os.environ)
        ).items()
        if value is not None and str(value).strip()
    }
    updates = {}
    # Local checkout launch avoids installed-package-relative data paths.
    if "MARKETMIND_APP_ROOT" not in explicit:
        if (
            not (Path.cwd() / "skills").is_dir()
            or not (Path.cwd() / "ui/templates").is_dir()
        ):
            parser.error(
                "Launch from the MarketMind checkout or set MARKETMIND_APP_ROOT"
            )
        updates["app_root"] = Path.cwd()
    if "MARKETMIND_STATE_DB" not in explicit:
        updates["state_db"] = Path.cwd() / ".state/orchestrator.sqlite3"
    if "MARKETMIND_FORECASTING_REPO" not in explicit:
        updates["forecasting_repo"] = Path.cwd() / ".state" / "research-workspace"
    if args.port is not None:
        updates["app_port"] = args.port
    settings = type(settings).model_validate(settings.model_dump() | updates)
    if args.command == "monitor-worker":
        import asyncio
        from .monitoring.worker import run_worker

        try:
            asyncio.run(run_worker(settings, daemon=args.daemon, once=args.once))
        except KeyboardInterrupt:
            pass
        return
    app = create_app(Application(settings))
    uvicorn.run(
        app, host="127.0.0.1", port=settings.app_port, access_log=False, workers=1
    )


if __name__ == "__main__":
    main()
