"""Vercel Serverless WSGI Entrypoint for CineMatch."""

from __future__ import annotations

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.app import create_app
from backend.scripts.import_seed import import_seed_if_empty

app = create_app()

with app.app_context():
    import_seed_if_empty(os.path.join(ROOT_DIR, "backend", "seed_snapshot.json.gz"))
