from agentic_pm.config import Settings


def test_database_url_escapes_special_characters():
    settings = Settings(
        _env_file=None,
        postgres_user="u",
        postgres_password="p@ss/word",
        postgres_host="db",
        postgres_port=5433,
        postgres_db="x",
    )
    assert settings.database_url == "postgresql://u:p%40ss%2Fword@db:5433/x"
