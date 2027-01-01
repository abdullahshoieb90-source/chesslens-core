"""Django settings for the Android build.

Reuses the desktop settings and overrides only what differs on a phone: the
writable data directory, the ASGI server (uvicorn instead of daphne) and the
loopback host. Selected by DJANGO_SETTINGS_MODULE in android/pysrc/chesslens_server.py.
"""

from __future__ import annotations

import os
from pathlib import Path

from config.settings import *  # noqa: F401,F403

DATA_DIR = Path(os.environ.get("CHESSLENS_DATA_DIR") or ".").expanduser()

# Daphne only exists to make `manage.py runserver` ASGI-aware on desktop; the app
# serves the ASGI application through uvicorn, so the package is not installed.
INSTALLED_APPS = [app for app in INSTALLED_APPS if app != "daphne"]

# The phone is the only user of this instance; detailed error pages are far more
# useful than a blank 500 when something goes wrong on a device.
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

_port = os.environ.get("CHESSLENS_PORT", "")
CSRF_TRUSTED_ORIGINS = (
    [f"http://127.0.0.1:{_port}", f"http://localhost:{_port}"] if _port else []
)

# Kept out of the app bundle: assets are read-only at runtime.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "db.sqlite3",
        "OPTIONS": {"timeout": 30},
    }
}

IMPORTED_GAMES_DIR = Path(
    os.environ.get("IMPORTED_GAMES_DIR") or (DATA_DIR / "imported_games")
)
IMPORTED_GAMES_DIR.mkdir(parents=True, exist_ok=True)
