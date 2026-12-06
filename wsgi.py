"""WSGI entry point for Gunicorn / Render / Railway / Docker."""

from backend.app import create_app

app = create_app()
