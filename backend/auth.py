
from functools import wraps

from flask import current_app, g, jsonify, request
from supabase import create_client

from uuid import UUID

def require_auth(route_function):
    @wraps(route_function)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")

        if not auth_header.startswith("Bearer "):
            return jsonify(error="Authentication required"), 401

        token = auth_header[7:].strip()

        if not token:
            return jsonify(error="Authentication required"), 401

        supabase_url = current_app.config.get("SUPABASE_URL")
        supabase_key = current_app.config.get("SUPABASE_PUBLISHABLE_KEY")

        if not supabase_url or not supabase_key:
            current_app.logger.error("Supabase Auth is not configured")
            return jsonify(error="Authentication unavailable"), 503

        try:
            client = create_client(supabase_url, supabase_key)

            # Ask Supabase Auth to validate this access token.
            response = client.auth.get_user(token)

            if not response.user:
                return jsonify(error="Invalid token"), 401

            # Store the verified user ID for inventory routes.
            g.user_id = UUID(response.user.id)

        except Exception:
            return jsonify(error="Invalid or expired token"), 401

        return route_function(*args, **kwargs)

    return wrapper
