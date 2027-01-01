"""Start the ChessLens Django server inside the Android app process.

Called once from `MainActivity` (through Chaquopy) with the app's files
directory and its native library directory. Returns the loopback port the
server is listening on so the WebView can load it.

Everything the desktop version gets from the command line — settings module,
database location, engine directory — is configured here through environment
variables before Django is imported.
"""

from __future__ import annotations

import logging
import os
import socket
import sys
import threading
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent

# Appended (not prepended) so real packages win if they are ever installable:
# vendor/ supplies pure-Python stand-ins for dependencies Android cannot build.
_VENDOR = _HERE / "vendor"
if _VENDOR.is_dir() and str(_VENDOR) not in sys.path:
    sys.path.append(str(_VENDOR))

logger = logging.getLogger("chesslens.android")

# Cold start runs Django's system checks and the migrations.
STARTUP_TIMEOUT = 180.0

_state: dict[str, int] = {}


def start(files_dir: str, native_lib_dir: str) -> int:
    """Boot the server and return the port it listens on (idempotent)."""
    if _state.get("port"):
        return _state["port"]

    data_dir = Path(files_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    _configure_environment(data_dir, Path(native_lib_dir))
    _configure_logging()
    _load_dotenv(data_dir)

    port = _free_port()
    os.environ["CHESSLENS_PORT"] = str(port)

    _bootstrap_django()
    _start_http_server(port)
    _state["port"] = port

    logger.info("ChessLens is serving on http://127.0.0.1:%d", port)
    _warm_engine_discovery()
    return port


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------
def _configure_environment(data_dir: Path, native_lib_dir: Path) -> None:
    tmp_dir = data_dir / "tmp"
    games_dir = data_dir / "imported_games"
    for directory in (tmp_dir, games_dir):
        directory.mkdir(parents=True, exist_ok=True)

    os.environ["CHESSLENS_ANDROID"] = "1"
    os.environ["CHESSLENS_DATA_DIR"] = str(data_dir)
    os.environ["DJANGO_SETTINGS_MODULE"] = "android_settings"
    os.environ["DEBUG"] = "True"
    os.environ["ALLOWED_HOSTS"] = "127.0.0.1,localhost"
    os.environ["IMPORTED_GAMES_DIR"] = str(games_dir)
    os.environ["TMPDIR"] = str(tmp_dir)
    os.environ.setdefault("HOME", str(data_dir))

    # Only the native library directory is executable, and the engine is
    # packaged there as libstockfish.so (see android/scripts/fetch-stockfish.sh).
    os.environ["STOCKFISH_DIR"] = str(native_lib_dir)
    engine = native_lib_dir / "libstockfish.so"
    if engine.is_file():
        logger.info("Stockfish engine: %s", engine)
    else:
        logger.warning("No Stockfish binary at %s — analysis will be unavailable", engine)


def _load_dotenv(data_dir: Path) -> None:
    """Pick up an optional .env dropped next to the database."""
    env_file = data_dir / ".env"
    if not env_file.is_file():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(env_file)
        logger.info("Loaded environment from %s", env_file)
    except Exception:  # pragma: no cover - dotenv is optional
        logger.warning("Could not read %s", env_file, exc_info=True)


def _configure_logging() -> None:
    level = os.environ.get("CHESSLENS_LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stdout,
        force=True,
    )
    # httpx logs every request at INFO; logcat is easier to read without it.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.error").setLevel(logging.WARNING)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


# ---------------------------------------------------------------------------
# Django
# ---------------------------------------------------------------------------
def _bootstrap_django() -> None:
    import django

    django.setup()

    from django.core.management import call_command

    try:
        call_command("migrate", interactive=False, verbosity=0)
        logger.info("Database ready")
    except Exception:  # pragma: no cover - surfaced in the app UI
        logger.exception("Migrations failed; continuing with an unmigrated database")


def _asgi_application():
    from django.conf import settings
    from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler
    from django.core.asgi import get_asgi_application

    application = get_asgi_application()
    if settings.DEBUG:
        # DEBUG never reaches the HTTP server, so the Django test server's static
        # file handling has to be wired up explicitly here.
        application = ASGIStaticFilesHandler(application)
    return application


def _start_http_server(port: int) -> None:
    """Serve the ASGI app from a dedicated thread with one persistent loop.

    uvicorn is used with the pure-Python h11 parser and the asyncio loop —
    uvloop/httptools have no Android builds, and the engine pool requires a
    single long-lived event loop (same constraint as the desktop server).
    """
    state: dict[str, object] = {"server": None, "error": None}

    def run() -> None:
        import asyncio

        from uvicorn import Config, Server

        asgi_app = _asgi_application()
        config = Config(
            app=asgi_app,
            host="127.0.0.1",
            port=port,
            loop="asyncio",
            http="h11",
            ws="none",
            lifespan="off",
            log_level="warning",
            access_log=False,
        )
        server = Server(config)
        state["server"] = server

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(server.serve())
        except BaseException as exc:  # noqa: BLE001 - reported to the caller
            state["error"] = exc
            logger.exception("Embedded HTTP server stopped: %s", exc)
        finally:
            asyncio.set_event_loop(None)
            try:
                loop.close()
            except Exception:  # pragma: no cover
                pass

    thread = threading.Thread(target=run, name="chesslens-http", daemon=True)
    thread.start()

    deadline = time.monotonic() + STARTUP_TIMEOUT
    while time.monotonic() < deadline:
        error = state["error"]
        if error is not None:
            raise RuntimeError(f"Embedded server failed: {error}")
        server = state["server"]
        if server is not None and getattr(server, "started", False):
            return
        time.sleep(0.05)

    raise RuntimeError("Embedded server did not start in time")


def _warm_engine_discovery() -> None:
    """Probe the bundled engine off the UI path so the first review is fast."""

    def run() -> None:
        try:
            from chess_engine.discovery import discover_engines

            engines = discover_engines()
            logger.info("Discovered %d engine(s): %s", len(engines), [e.name for e in engines])
            if not engines:
                logger.warning("No Stockfish engines found — reviews will fail until one is available")
        except Exception:  # pragma: no cover - diagnostic only
            logger.exception("Engine discovery failed")

    threading.Thread(target=run, name="chesslens-engines", daemon=True).start()
