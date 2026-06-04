import json
from pathlib import Path

from pydantic_settings import BaseSettings


DB_TABLES_PATH = Path(__file__).resolve().parent.parent.parent / "db_tables.json"


def load_db_tables_mapping() -> dict[str, list[str]]:
    """Load db_tables.json: {db_name: [table1, table2, ...]}"""
    with open(DB_TABLES_PATH) as f:
        return json.load(f)


def get_table_to_dbs_mapping() -> dict[str, list[str]]:
    """Invert the mapping: {table_name: [db1, db2, ...]}"""
    db_tables = load_db_tables_mapping()
    table_to_dbs: dict[str, list[str]] = {}
    for db_name, tables in db_tables.items():
        for table in tables:
            table_to_dbs.setdefault(table, []).append(db_name)
    return table_to_dbs


class Settings(BaseSettings):
    APP_NAME: str = "db-proj"
    DEBUG: bool = False

    # PostgreSQL connection defaults
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"

    def get_database_url(self, db_name: str) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{db_name}"
        )

    # Logging
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"


settings = Settings()
table_to_dbs = get_table_to_dbs_mapping()
