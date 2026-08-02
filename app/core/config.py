"""Settings, read from the environment (and `.env` locally)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://tracky:tracky@localhost:5432/tracky"

    # No auth in the MVP; every query filters on this.
    single_user_id: int = 1

    # Unused until slice 2.
    github_token: str = ""

    sql_echo: bool = False


settings = Settings()
