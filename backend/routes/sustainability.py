"""Authenticated sustainability analytics endpoints."""

from flask import Blueprint, g, jsonify

from backend.auth import require_auth
from backend.services.sustainability import (
    get_sustainability_summary,
)


sustainability_bp = Blueprint(
    "sustainability",
    __name__,
    url_prefix="/api/sustainability",
)


@sustainability_bp.get("/summary")
@require_auth
def get_summary():
    """Return private sustainability statistics and achievements."""

    response = jsonify(
        get_sustainability_summary(g.user_id)
    )

    response.headers["Cache-Control"] = "private, no-store"

    return response, 200
