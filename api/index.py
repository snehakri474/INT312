"""Vercel Serverless WSGI Entrypoint for CineMatch."""

from __future__ import annotations

import os
import sys
from urllib.parse import parse_qsl, urlencode

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.app import create_app
from backend.scripts.import_seed import import_seed_if_empty


class VercelPathMiddleware:
    """Restore original /api/... PATH_INFO when Vercel rewrites to /api/index."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        raw_qs = environ.get("QUERY_STRING", "")
        if "__vpath=" in raw_qs:
            pairs = parse_qsl(raw_qs, keep_blank_values=True)
            restored_path = None
            kept = []
            for k, v in pairs:
                if k == "__vpath" and restored_path is None:
                    restored_path = v
                else:
                    kept.append((k, v))
            if restored_path:
                environ["PATH_INFO"] = restored_path
            environ["QUERY_STRING"] = urlencode(kept)
        elif environ.get("PATH_INFO") in ("/api/index", "/api/index.py"):
            for header_key in ("HTTP_X_MATCHED_PATH", "RAW_URI", "REQUEST_URI", "HTTP_X_ORIGINAL_URL"):
                candidate = environ.get(header_key)
                if candidate and candidate.startswith("/api/") and not candidate.startswith("/api/index"):
                    environ["PATH_INFO"] = candidate.split("?", 1)[0]
                    break
        return self.wsgi_app(environ, start_response)


flask_app = create_app()
with flask_app.app_context():
    import_seed_if_empty(os.path.join(ROOT_DIR, "backend", "seed_snapshot.json.gz"))

flask_app.wsgi_app = VercelPathMiddleware(flask_app.wsgi_app)
app = flask_app
