"""Serve the compiled React application in production."""

from pathlib import Path

from flask import Blueprint, abort, send_from_directory


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DIST_DIR = PROJECT_ROOT / "frontend" / "dist"

frontend_bp = Blueprint("frontend", __name__)

SPA_ROUTES = {
    "",
    "pantry",
    "recipes",
    "expirations",
    "grocerylist",
    "sustainability",
    "login",
    "auth/callback",
}


@frontend_bp.get("/")
@frontend_bp.get("/<path:path>")
def serve_frontend(path=""):
    """Serve static assets or a known React navigation route."""

    # Never replace missing API responses with React HTML.
    if path == "api" or path.startswith("api/"):
        abort(404)

    if not DIST_DIR.is_dir():
        abort(404)

    candidate = (DIST_DIR / path).resolve()

    # Prevent access to files outside the compiled frontend.
    if not candidate.is_relative_to(DIST_DIR.resolve()):
        abort(404)

    if path and candidate.is_file():
        response = send_from_directory(DIST_DIR, path)

        if path.startswith("assets/"):
            response.headers["Cache-Control"] = (
                "public, max-age=31536000, immutable"
            )

        return response

    if path.rstrip("/") not in SPA_ROUTES:
        abort(404)

    response = send_from_directory(DIST_DIR, "index.html")
    response.headers["Cache-Control"] = "no-cache"

    return response
