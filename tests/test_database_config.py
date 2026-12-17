import pytest

from config import _database_uri_from_env


def test_postgres_database_url_uses_psycopg(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://user:password@db.example/app")
    monkeypatch.delenv("POSTGRES_URL", raising=False)

    assert _database_uri_from_env() == "postgresql+psycopg://user:password@db.example/app"


def test_vercel_requires_a_persistent_database_url(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)

    with pytest.raises(RuntimeError, match="managed PostgreSQL"):
        _database_uri_from_env()
