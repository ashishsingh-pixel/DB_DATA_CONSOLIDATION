from fastapi import APIRouter, HTTPException, Query

from app.core.config import table_to_dbs
from app.core.database import fetch_table_from_all_dbs, fetch_table_with_date_filter
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/tables", tags=["tables"])


@router.get("/")
async def list_tables():
    """List all available tables and their source databases."""
    return {table: dbs for table, dbs in sorted(table_to_dbs.items())}


@router.get("/lsq_opportunity")
async def get_lsq_opportunity(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)", pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)", pattern=r"^\d{4}-\d{2}-\d{2}$"),
):
    """Fetch lsq_opportunity from all databases, filtered by created_on date range."""
    logger.info(f"Fetching lsq_opportunity ({start_date} to {end_date}) across all databases")
    data, errors = await fetch_table_with_date_filter("lsq_opportunity", start_date, end_date)
    return {"table": "lsq_opportunity", "databases": table_to_dbs.get("lsq_opportunity", []), "start_date": start_date, "end_date": end_date, "count": len(data), "results": data, "errors": errors}


@router.get("/iit_token_payment")
async def get_iit_token_payment(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)", pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)", pattern=r"^\d{4}-\d{2}-\d{2}$"),
):
    """Fetch iit_token_payment from all databases, filtered by token_date range."""
    logger.info(f"Fetching iit_token_payment ({start_date} to {end_date}) across all databases")
    data, errors = await fetch_table_with_date_filter("iit_token_payment", start_date, end_date)
    return {"table": "iit_token_payment", "databases": table_to_dbs.get("iit_token_payment", []), "start_date": start_date, "end_date": end_date, "count": len(data), "results": data, "errors": errors}


@router.get("/full_payments")
async def get_full_payments(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)", pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)", pattern=r"^\d{4}-\d{2}-\d{2}$"),
):
    """Fetch full_payments from all databases, filtered by full_payment_date range."""
    logger.info(f"Fetching full_payments ({start_date} to {end_date}) across all databases")
    data, errors = await fetch_table_with_date_filter("full_payments", start_date, end_date)
    return {"table": "full_payments", "databases": table_to_dbs.get("full_payments", []), "start_date": start_date, "end_date": end_date, "count": len(data), "results": data, "errors": errors}


@router.get("/{table_name}")
async def get_table_data(table_name: str):
    """Fetch all data for a table from all databases that contain it."""
    if table_name not in table_to_dbs:
        raise HTTPException(status_code=404, detail=f"Table '{table_name}' not found in db_tables.json")

    logger.info(f"Fetching data from '{table_name}' across databases: {table_to_dbs[table_name]}")
    data = await fetch_table_from_all_dbs(table_name)
    return {"table": table_name, "databases": table_to_dbs[table_name], "count": len(data), "results": data}
