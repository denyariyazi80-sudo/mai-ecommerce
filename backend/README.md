# MAI E-Commerce Backend

## Development

Use Python 3.12 or newer.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API documentation is available at `/api/v1/docs` while the development server is running.

## Tests

```bash
cd backend
pytest
```

## Current scope

This is the API foundation only. Authentication, database connectivity, migrations, catalog, cart, orders, payments, shipping, affiliate, and loyalty modules have not yet been implemented.
