"""WSGI entry point for Gunicorn, PythonAnywhere, Render, and Docker."""

from __future__ import annotations

import os

from backend.app import create_app
from backend.config import BASE_DIR
from backend.scripts.import_seed import import_seed_if_empty

app = create_app()
application = app

with app.app_context():
    import_seed_if_empty(os.path.join(BASE_DIR, "backend", "seed_snapshot.json.gz"))
