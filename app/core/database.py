import asyncio
import ssl

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text, bindparam, String

from app.core.config import settings, table_to_dbs
from app.core.logging import get_logger

logger = get_logger(__name__)

# Limit concurrent DB connections to avoid overwhelming PG server
_semaphore = asyncio.Semaphore(20)


class Base(DeclarativeBase):
    pass


# Create engines for all configured databases
_engines: dict[str, any] = {}
_session_factories: dict[str, async_sessionmaker] = {}


def _rds_ssl_context() -> ssl.SSLContext:
    """RDS requires SSL; use relaxed verify for managed CA chains."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _get_engine(db_name: str):
    if db_name not in _engines:
        url = settings.get_database_url(db_name)
        _engines[db_name] = create_async_engine(
            url,
            echo=settings.DEBUG,
            pool_size=3,
            max_overflow=7,
            connect_args={"ssl": _rds_ssl_context(), "timeout": 15},
        )
        _session_factories[db_name] = async_sessionmaker(
            _engines[db_name], class_=AsyncSession, expire_on_commit=False
        )
    return _engines[db_name]


def get_session_factory(db_name: str) -> async_sessionmaker:
    _get_engine(db_name)
    return _session_factories[db_name]


async def _fetch_from_single_db(table_name: str, db_name: str) -> list[dict]:
    """Fetch all rows from a table in a single database."""
    factory = get_session_factory(db_name)
    results = []
    async with _semaphore:
        try:
            async with factory() as session:
                query = text(f'SELECT * FROM "{table_name}"')
                result = await session.execute(query)
                rows = result.mappings().all()

                for row in rows:
                    row_dict = dict(row)
                    row_dict["_source_db"] = db_name
                    results.append(row_dict)

                logger.info(f"Fetched {len(rows)} rows from '{table_name}' in '{db_name}'")

        except Exception as e:
            logger.error(f"Error fetching '{table_name}' from '{db_name}': {e}")

    return results


async def fetch_table_from_all_dbs(table_name: str) -> list[dict]:
    """Fetch all rows from a table across all databases concurrently."""
    db_list = table_to_dbs.get(table_name)
    if not db_list:
        logger.warning(f"Table '{table_name}' not found in db_tables.json mapping")
        return []

    tasks = [_fetch_from_single_db(table_name, db_name) for db_name in db_list]
    results = await asyncio.gather(*tasks)

    return [row for rows in results for row in rows]


# Date filter queries per table (each table stores dates differently)
DATE_FILTER_QUERIES = {
    "lsq_opportunity": """
        SELECT * FROM "lsq_opportunity"
        WHERE created_on IS NOT NULL
          AND TRIM(created_on) <> ''
          AND (
            (TRIM(created_on) ~ '^[0-9]{1,2}-[0-9]{1,2}-[0-9]{4} [0-9]{2}:[0-9]{2}$'
              AND TO_TIMESTAMP(TRIM(created_on), 'DD-MM-YYYY HH24:MI') >= TO_TIMESTAMP(:start_date, 'YYYY-MM-DD')
              AND TO_TIMESTAMP(TRIM(created_on), 'DD-MM-YYYY HH24:MI') < TO_TIMESTAMP(:end_date, 'YYYY-MM-DD'))
            OR
            (TRIM(created_on) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'
              AND TO_TIMESTAMP(TRIM(created_on), 'YYYY-MM-DD HH24:MI:SS') >= TO_TIMESTAMP(:start_date, 'YYYY-MM-DD')
              AND TO_TIMESTAMP(TRIM(created_on), 'YYYY-MM-DD HH24:MI:SS') < TO_TIMESTAMP(:end_date, 'YYYY-MM-DD'))
          )
    """,
    "iit_token_payment": """
        SELECT * FROM "iit_token_payment"
        WHERE token_date IS NOT NULL
          AND TRIM(token_date) <> ''
          AND (
            (TRIM(token_date) ~ '^[0-9]{1,2}-[A-Za-z]{3}-[0-9]{4}$'
              AND TO_DATE(TRIM(token_date), 'DD-Mon-YYYY') >= TO_DATE(:start_date, 'YYYY-MM-DD')
              AND TO_DATE(TRIM(token_date), 'DD-Mon-YYYY') < TO_DATE(:end_date, 'YYYY-MM-DD'))
            OR
            (TRIM(token_date) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
              AND TO_DATE(TRIM(token_date), 'YYYY-MM-DD') >= TO_DATE(:start_date, 'YYYY-MM-DD')
              AND TO_DATE(TRIM(token_date), 'YYYY-MM-DD') < TO_DATE(:end_date, 'YYYY-MM-DD'))
          )
    """,
    "full_payments": """
        SELECT * FROM "full_payments"
        WHERE full_payment_date IS NOT NULL
          AND TRIM(full_payment_date) <> ''
          AND (
            (TRIM(full_payment_date) ~ '^[0-9]{1,2}-[A-Za-z]{3}-[0-9]{4}$'
              AND TO_DATE(TRIM(full_payment_date), 'DD-Mon-YYYY') >= TO_DATE(:start_date, 'YYYY-MM-DD')
              AND TO_DATE(TRIM(full_payment_date), 'DD-Mon-YYYY') < TO_DATE(:end_date, 'YYYY-MM-DD'))
            OR
            (TRIM(full_payment_date) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
              AND TO_DATE(TRIM(full_payment_date), 'YYYY-MM-DD') >= TO_DATE(:start_date, 'YYYY-MM-DD')
              AND TO_DATE(TRIM(full_payment_date), 'YYYY-MM-DD') < TO_DATE(:end_date, 'YYYY-MM-DD'))
          )
    """,
}


async def _fetch_filtered_from_single_db(
    table_name: str, db_name: str, query_template: str, start_date: str, end_date: str
) -> tuple[list[dict], str | None]:
    """Fetch filtered rows from a table in a single database."""
    factory = get_session_factory(db_name)
    results = []
    error = None
    async with _semaphore:
        try:
            async with factory() as session:
                query = text(query_template).bindparams(
                    bindparam("start_date", type_=String),
                    bindparam("end_date", type_=String),
                )
                result = await session.execute(query, {"start_date": start_date, "end_date": end_date})
                rows = result.mappings().all()

                for row in rows:
                    row_dict = dict(row)
                    row_dict["_source_db"] = db_name
                    results.append(row_dict)

                logger.info(f"Fetched {len(rows)} rows from '{table_name}' in '{db_name}' (date: {start_date} to {end_date})")

        except Exception as e:
            error = str(e)
            logger.error(f"Error fetching '{table_name}' from '{db_name}': {e}")

    return results, error


async def fetch_table_with_date_filter(table_name: str, start_date: str, end_date: str) -> tuple[list[dict], list[dict]]:
    """Fetch rows from a table across all DBs concurrently, filtered by date range."""
    db_list = table_to_dbs.get(table_name)
    if not db_list:
        logger.warning(f"Table '{table_name}' not found in db_tables.json mapping")
        return [], []

    query_template = DATE_FILTER_QUERIES.get(table_name)
    if not query_template:
        logger.error(f"No date filter query defined for table '{table_name}'")
        return [], []

    tasks = [
        _fetch_filtered_from_single_db(table_name, db_name, query_template, start_date, end_date)
        for db_name in db_list
    ]
    results = await asyncio.gather(*tasks)

    rows = []
    errors = []
    for db_name, (db_rows, err) in zip(db_list, results):
        rows.extend(db_rows)
        if err:
            errors.append({"database": db_name, "error": err})

    return rows, errors


async def dispose_all_engines():
    for engine in _engines.values():
        await engine.dispose()
    _engines.clear()
    _session_factories.clear()
