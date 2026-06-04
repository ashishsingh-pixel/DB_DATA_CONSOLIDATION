# db-proj

FastAPI service that fetches data from PostgreSQL tables across multiple databases. The DB-to-table mapping is driven by `db_tables.json`.

## Project Structure

```
db-proj/
├── app/
│   ├── main.py              # FastAPI app entrypoint
│   ├── api/
│   │   └── tables.py        # API routes
│   ├── core/
│   │   ├── config.py        # Settings & JSON mapping loader
│   │   ├── database.py      # Async SQLAlchemy multi-DB engine manager
│   │   └── logging.py       # Logging setup
│   └── models/
├── db_tables.json           # DB → tables mapping
├── requirements.txt
└── .env                     # Environment variables
```

## Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment variables in .env
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
```

## Configuration

### db_tables.json

Defines which tables exist in which databases:

```json
{
  "AI2_DE4": ["campaign_performance", "campaigns", "creatives"],
  "AI3_DE5": ["campaign_performance", "campaigns"]
}
```

The app inverts this mapping at startup so it knows which databases to query for each table.

## Run

```bash
uvicorn app.main:app --reload
```

Server starts at `http://127.0.0.1:8000`

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/api/tables/` | List all tables and their source databases |
| GET | `/api/tables/{table_name}` | Fetch all rows for a table from all databases that contain it |

### Example

```bash
# List available tables
curl http://127.0.0.1:8000/api/tables/

# Fetch data from campaign_performance across all DBs
curl http://127.0.0.1:8000/api/tables/campaign_performance
```

### Response Format

```json
{
  "table": "campaign_performance",
  "databases": ["AI2_DE4", "AI3_DE5", "AI4_DE6"],
  "count": 150,
  "results": [
    {"col1": "value", "_source_db": "AI2_DE4"},
    {"col1": "value", "_source_db": "AI3_DE5"}
  ]
}
```

Each row includes `_source_db` to identify which database it came from.

## Docs

Interactive API docs available at:
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
