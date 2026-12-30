import os


def _require_env(key: str, dev_fallback: str | None = None) -> str:
    """
    Return the env var value.
    - In production (FLASK_ENV != 'development'), a missing key is a hard crash.
    - In development, a dev_fallback is allowed (with a loud warning).
    """
    value = os.environ.get(key)
    if value:
        return value
    if os.environ.get('FLASK_ENV') == 'development' and dev_fallback is not None:
        print(f"[CONFIG WARNING] {key} not set — using insecure dev fallback. DO NOT use in production.")
        return dev_fallback
    raise RuntimeError(
        f"[CONFIG] Required environment variable '{key}' is not set. "
        f"Set it in your .env file or environment before starting the server."
    )


class Config:
    # ── Database ────────────────────────────────────────────────────────────
    # Render's DATABASE_URL starts with postgres:// — SQLAlchemy requires postgresql://
    _db_url = _require_env(
        'DATABASE_URL',
        dev_fallback='postgresql://postgres:postgres123@localhost/college_event_hub'
    )
    if _db_url.startswith("postgres://"):
        _db_url = _db_url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif _db_url.startswith("postgresql://"):
        _db_url = _db_url.replace("postgresql://", "postgresql+psycopg2://", 1)

    SQLALCHEMY_DATABASE_URI = _db_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Timeouts & connection health (Postgres only; SQLite rejects Postgres options)
    if _db_url.startswith("postgresql"):
        from urllib.parse import urlparse
        parsed = urlparse(_db_url)
        host = (parsed.hostname or "").lower()
        connect_args = {"connect_timeout": 10}

        if host.endswith(".neon.tech"):
            # Neon requires SNI or an explicit endpoint=<id> startup option on older libpq.
            # Passing connect_args["options"] overrides any URL ?options= param, and Neon's
            # PgBouncer pooler (-pooler) rejects startup -c statement_timeout=.
            endpoint_id = host.split(".", 1)[0].removesuffix("-pooler")
            if "-pooler" in host.split(".", 1)[0]:
                connect_args["options"] = f"endpoint={endpoint_id}"
            else:
                connect_args["options"] = f"endpoint={endpoint_id} -c statement_timeout=10000"
        else:
            connect_args["options"] = "-c statement_timeout=10000"

        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "pool_recycle": 300,
            "connect_args": connect_args,
        }
    else:
        SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # ── Auth ────────────────────────────────────────────────────────────────
    # NEVER leave this as a hardcoded string in production.
    JWT_SECRET_KEY = _require_env(
        'JWT_SECRET_KEY',
        dev_fallback='dev-only-insecure-secret-do-not-deploy'
    )
    JWT_ACCESS_TOKEN_EXPIRES = 86400  # 24 hours

    # ── File Uploads ────────────────────────────────────────────────────────
    UPLOAD_FOLDER = 'uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB
