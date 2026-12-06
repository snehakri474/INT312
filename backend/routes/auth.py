"""Authentication routes: register, login, logout, current user."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from sqlalchemy import func

from backend.extensions import db
from backend.models.rating import Rating
from backend.models.user import RevokedToken, User
from backend.models.watchlist import Watchlist

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    display_name = (data.get("display_name") or "").strip()

    if len(username) < 3 or len(username) > 64:
        return jsonify({"error": "Username must be between 3 and 64 characters."}), 400
    if "@" not in email or "." not in email:
        return jsonify({"error": "Please provide a valid email address."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long."}), 400

    existing_user = User.query.filter(
        (func.lower(User.username) == username.lower())
        | (func.lower(User.email) == email)
    ).first()
    if existing_user:
        return jsonify({"error": "An account with that username or email already exists."}), 409

    user = User(
        username=username,
        email=email,
        display_name=display_name or username,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    access_token = create_access_token(identity=str(user.id))
    return (
        jsonify(
            {
                "message": "Account created successfully.",
                "access_token": access_token,
                "user": user.to_dict(),
            }
        ),
        201,
    )


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    identifier = (
        data.get("identifier") or data.get("email") or data.get("username") or ""
    ).strip()
    password = data.get("password") or ""

    if not identifier or not password:
        return jsonify({"error": "Email/username and password are required."}), 400

    user = User.query.filter(
        (func.lower(User.email) == identifier.lower())
        | (func.lower(User.username) == identifier.lower())
    ).first()

    if user is None or not user.check_password(password):
        return jsonify({"error": "Invalid credentials."}), 401

    access_token = create_access_token(identity=str(user.id))
    return jsonify(
        {
            "message": "Signed in successfully.",
            "access_token": access_token,
            "user": user.to_dict(),
        }
    )


@auth_bp.post("/logout")
@jwt_required()
def logout():
    jti = get_jwt().get("jti")
    if jti and not RevokedToken.query.filter_by(jti=jti).first():
        db.session.add(RevokedToken(jti=jti))
        db.session.commit()
    return jsonify({"message": "Logged out successfully."})


@auth_bp.get("/me")
@jwt_required()
def me():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"error": "User not found."}), 404

    ratings_q = Rating.query.filter_by(user_id=user_id)
    total_ratings = ratings_q.count()
    avg_rating = (
        db.session.query(func.avg(Rating.rating))
        .filter(Rating.user_id == user_id)
        .scalar()
    )
    watchlist_total = Watchlist.query.filter_by(user_id=user_id).count()
    watched_total = Watchlist.query.filter_by(user_id=user_id, watched=True).count()

    return jsonify(
        {
            "user": user.to_dict(),
            "stats": {
                "total_ratings": int(total_ratings),
                "avg_rating": round(float(avg_rating or 0.0), 2),
                "watchlist_total": int(watchlist_total),
                "watched_total": int(watched_total),
            },
        }
    )
