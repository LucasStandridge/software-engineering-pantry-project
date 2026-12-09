"""Regression tests for production configuration and frontend hosting."""

import pytest

from backend.app import create_app
from backend import config
from backend.routes import frontend


REQUIRED_VARIABLES = (
    "DATABASE_URL",
    "SUPABASE_URL",
    "SUPABASE_PUBLISHABLE_KEY",
    "USDA_API_KEY",
)


@pytest.fixture
def clean_environment(monkeypatch):
    # Prevent local credentials from entering configuration tests.
    monkeypatch.setattr(
        config, "load_dotenv", lambda *args, **kwargs: None
    )

    for key in (*REQUIRED_VARIABLES, "APP_ENV"):
        monkeypatch.delenv(key, raising=False)

    return monkeypatch


@pytest.fixture
def production_environment(clean_environment):
    values = {
        "APP_ENV": "production",
        "DATABASE_URL": "postgresql://test:fake@localhost/test",
        "SUPABASE_URL": "https://example.supabase.co",
        "SUPABASE_PUBLISHABLE_KEY": "test-publishable-key",
        "USDA_API_KEY": "test-usda-key",
    }

    for key, value in values.items():
        clean_environment.setenv(key, value)

    return clean_environment


def test_development_defaults_to_sqlite(clean_environment):
    result = config.load_configuration()

    assert result["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:///")
    assert result["SQLALCHEMY_TRACK_MODIFICATIONS"] is False


@pytest.mark.parametrize("scheme", [
    "postgres",
    "postgresql",
    "postgresql+psycopg",
])
def test_postgres_url_normalization(clean_environment, scheme):
    clean_environment.setenv(
        "DATABASE_URL",
        f"{scheme}://test:fake@localhost/test",
    )

    result = config.load_configuration()

    assert result["SQLALCHEMY_DATABASE_URI"] == (
        "postgresql+psycopg://test:fake@localhost/test"
    )


@pytest.mark.parametrize("missing_key", REQUIRED_VARIABLES)
def test_production_requires_configuration(
    production_environment, missing_key
):
    production_environment.delenv(missing_key)

    with pytest.raises(RuntimeError, match=missing_key):
        config.load_configuration()


def test_production_rejects_sqlite(production_environment):
    production_environment.setenv(
        "DATABASE_URL", "sqlite:///:memory:"
    )

    with pytest.raises(
        RuntimeError, match="Production requires a PostgreSQL database"
    ):
        config.load_configuration()


def test_valid_production_configuration(production_environment):
    result = config.load_configuration()

    assert result["SQLALCHEMY_DATABASE_URI"].startswith(
        "postgresql+psycopg://"
    )
    assert result["SUPABASE_URL"] == "https://example.supabase.co"
    assert result["SUPABASE_PUBLISHABLE_KEY"] == "test-publishable-key"
    assert result["USDA_API_KEY"] == "test-usda-key"


@pytest.fixture
def hosted_client(tmp_path, clean_environment):
    clean_environment.setenv("APP_ENV", "development")
    clean_environment.setenv("DATABASE_URL", "sqlite:///:memory:")

    dist = tmp_path / "dist"
    dist.mkdir()

    (dist / "index.html").write_text(
        "<html><body>PantryPlanner test frontend</body></html>"
    )

    assets = dist / "assets"
    assets.mkdir()

    (assets / "index-test.js").write_text("console.log('test');")
    (dist / "favicon.svg").write_text("<svg></svg>")

    # Deliberately place a synthetic file outside the public directory.
    private_file = tmp_path / "private.txt"
    private_file.write_text("PRIVATE_TEST_CONTENT")

    (dist / "outside.txt").symlink_to(private_file)

    clean_environment.setattr(frontend, "DIST_DIR", dist)

    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
    })

    return app.test_client()


@pytest.mark.parametrize("route", [
    "/",
    "/pantry",
    "/recipes",
    "/expirations",
    "/grocerylist",
    "/sustainability",
    "/login",
    "/auth/callback",
])
def test_frontend_navigation(hosted_client, route):
    response = hosted_client.get(route)

    assert response.status_code == 200
    assert b"PantryPlanner test frontend" in response.data
    assert response.headers["Cache-Control"] == "no-cache"


def test_hashed_asset_caching(hosted_client):
    response = hosted_client.get("/assets/index-test.js")

    assert response.status_code == 200
    assert b"console.log" in response.data
    assert "immutable" in response.headers["Cache-Control"]
    assert "max-age=31536000" in response.headers["Cache-Control"]


def test_public_static_file(hosted_client):
    response = hosted_client.get("/favicon.svg")

    assert response.status_code == 200
    assert b"<svg>" in response.data


def test_health_endpoint_remains_available(hosted_client):
    response = hosted_client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


@pytest.mark.parametrize("route", [
    "/api/nonexistent",
    "/api",
    "/unknown-page",
    "/assets/missing.js",
    "/../private.txt",
    "/%2e%2e/private.txt",
    "/outside.txt",
])
def test_invalid_routes_do_not_serve_frontend_or_private_files(
    hosted_client, route
):
    response = hosted_client.get(route)

    assert response.status_code == 404
    assert b"PantryPlanner test frontend" not in response.data
    assert b"PRIVATE_TEST_CONTENT" not in response.data


def test_missing_frontend_build(
    hosted_client, clean_environment, tmp_path
):
    clean_environment.setattr(
        frontend, "DIST_DIR", tmp_path / "missing"
    )

    response = hosted_client.get("/")

    assert response.status_code == 404

    health = hosted_client.get("/api/health")
    assert health.status_code == 200


@pytest.fixture
def local_config_files(tmp_path, monkeypatch):
    """Use isolated environment files instead of real credentials."""
    root = tmp_path
    backend = root / "backend"
    backend.mkdir()

    monkeypatch.setattr(config, "PROJECT_ROOT", root)
    monkeypatch.setattr(config, "BASE_DIR", backend)

    for key in (*REQUIRED_VARIABLES, "APP_ENV"):
        monkeypatch.delenv(key, raising=False)

    monkeypatch.setenv("APP_ENV", "development")

    return root, backend


def test_backend_env_local_is_supported(local_config_files):
    _, backend = local_config_files

    (backend / ".env.local").write_text(
        "SUPABASE_URL=https://local-test.supabase.co\n"
        "SUPABASE_PUBLISHABLE_KEY=local-test-key\n"
    )

    result = config.load_configuration()

    assert result["SUPABASE_URL"] == "https://local-test.supabase.co"
    assert result["SUPABASE_PUBLISHABLE_KEY"] == "local-test-key"


def test_env_local_preserves_existing_configuration(local_config_files):
    root, backend = local_config_files

    (root / ".env").write_text(
        "SUPABASE_URL=https://root-test.supabase.co\n"
    )

    (backend / ".env").write_text(
        "SUPABASE_PUBLISHABLE_KEY=backend-test-key\n"
    )

    (backend / ".env.local").write_text(
        "SUPABASE_URL=https://local-test.supabase.co\n"
        "SUPABASE_PUBLISHABLE_KEY=local-test-key\n"
        "USDA_API_KEY=local-usda-key\n"
    )

    result = config.load_configuration()

    assert result["SUPABASE_URL"] == "https://root-test.supabase.co"
    assert result["SUPABASE_PUBLISHABLE_KEY"] == "backend-test-key"
    assert result["USDA_API_KEY"] == "local-usda-key"


def test_runtime_environment_overrides_local_files(
    local_config_files, monkeypatch
):
    root, backend = local_config_files

    for path in (
        root / ".env",
        backend / ".env",
        backend / ".env.local",
    ):
        path.write_text("SUPABASE_PUBLISHABLE_KEY=file-test-key\n")

    monkeypatch.setenv(
        "SUPABASE_PUBLISHABLE_KEY", "runtime-test-key"
    )

    result = config.load_configuration()

    assert result["SUPABASE_PUBLISHABLE_KEY"] == "runtime-test-key"
