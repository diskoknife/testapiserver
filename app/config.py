"""Application configuration sourced from environment variables.

Credentials (Mongo user/password and the NewsAPI key) can be provided either
directly via an environment variable or by pointing a ``*_FILE`` variable at a
mounted file. The file form is what the Kubernetes deployment uses so that the
credential-rotation CronJob can swap the secret on disk and the app can simply
re-read it on reconnect.
"""

import os
from urllib.parse import quote_plus


def _from_file_or_env(value_env: str, file_env: str, default: str = "") -> str:
    """Return a secret read from a mounted file if present, else from env."""
    file_path = os.getenv(file_env)
    if file_path and os.path.isfile(file_path):
        with open(file_path, encoding="utf-8") as handle:
            return handle.read().strip()
    return os.getenv(value_env, default)


class Settings:
    """Runtime settings. Rebuilt on demand so rotated secrets are picked up."""

    def __init__(self) -> None:
        self.mongo_host = os.getenv("MONGO_HOST", "mongo")
        self.mongo_port = int(os.getenv("MONGO_PORT", "27017"))
        self.mongo_db = os.getenv("MONGO_DB", "newsproxy")
        self.mongo_auth_source = os.getenv("MONGO_AUTH_SOURCE", "admin")
        self.mongo_user = _from_file_or_env("MONGO_USER", "MONGO_USER_FILE", "root")
        self.mongo_password = _from_file_or_env(
            "MONGO_PASSWORD", "MONGO_PASSWORD_FILE", "example"
        )

        self.news_api_url = os.getenv(
            "NEWS_API_URL", "https://newsapi.org/v2/everything"
        )
        self.news_api_key = _from_file_or_env("NEWS_API_KEY", "NEWS_API_KEY_FILE", "")

        self.history_default = int(os.getenv("HISTORY_DEFAULT", "10"))
        self.request_timeout = float(os.getenv("REQUEST_TIMEOUT", "10"))

    @property
    def mongo_uri(self) -> str:
        user = quote_plus(self.mongo_user)
        password = quote_plus(self.mongo_password)
        return (
            f"mongodb://{user}:{password}@{self.mongo_host}:{self.mongo_port}/"
            f"?authSource={self.mongo_auth_source}"
        )


def get_settings() -> Settings:
    """Build a fresh Settings instance (re-reads rotated secret files)."""
    return Settings()
