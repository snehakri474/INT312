"""CineMatch Flask Application Factory."""

from __future__ import annotations

import os
from typing import Optional

from flask import Flask, jsonify, send_from_directory

from backend.config import BASE_DIR, Config
from backend.extensions import bcrypt, cors, db, jwt
from backend.models.user import RevokedToken
from backend.routes.analytics import analytics_bp
from backend.routes.auth import auth_bp
from backend.routes.movies import movies_bp
from backend.routes.ratings import ratings_bp
from backend.routes.recommendations import recommendations_bp
from backend.routes.watchlist import watchlist_bp

FRONTEND_DIST_DIR = os.path.join(BASE_DIR, "frontend", "dist")


def create_app(config_object: Optional[object] = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object or Config)

    db.init_app(app)
    bcrypt.init_app(app)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": "*"}},
        supports_credentials=False,
    )

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(_jwt_header, jwt_payload) -> bool:
        jti = jwt_payload.get("jti")
        if not jti:
            return False
        return RevokedToken.query.filter_by(jti=jti).first() is not None

    @jwt.revoked_token_loader
    def revoked_token_response(_jwt_header, _jwt_payload):
        return jsonify({"error": "Session has been logged out. Please sign in again."}), 401

    @jwt.unauthorized_loader
    def missing_token_response(reason):
        return jsonify({"error": f"Authentication required ({reason})."}), 401

    @jwt.invalid_token_loader
    def invalid_token_response(reason):
        return jsonify({"error": f"Invalid authentication token ({reason})."}), 401

    app.register_blueprint(auth_bp)
    app.register_blueprint(movies_bp)
    app.register_blueprint(recommendations_bp)
    app.register_blueprint(ratings_bp)
    app.register_blueprint(watchlist_bp)
    app.register_blueprint(analytics_bp)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "cinematch-api"})

    @app.errorhandler(404)
    def not_found(err):
        from flask import request

        if request.path.startswith("/api/"):
            return jsonify({"error": "API endpoint not found."}), 404
        return jsonify({"error": "Not found."}), 404

    # Serve built React SPA in production when frontend/dist exists
    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def serve_spa(path: str):
        if path.startswith("api/"):
            return jsonify({"error": "API endpoint not found."}), 404
        if not os.path.isdir(FRONTEND_DIST_DIR):
            return jsonify(
                {
                    "service": "cinematch-api",
                    "status": "ok",
                    "message": "Frontend build not found. Run `cd frontend && npm run build` or use Vite dev server.",
                }
            )
        target = os.path.join(FRONTEND_DIST_DIR, path)
        if path and os.path.isfile(target):
            return send_from_directory(FRONTEND_DIST_DIR, path)
        return send_from_directory(FRONTEND_DIST_DIR, "index.html")

    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=os.getenv("FLASK_ENV") == "development")
