# MAI E-Commerce Backend

## Current implementation

- FastAPI application and versioned API.
- Health endpoint: `GET /health`.
- Buyer registration: `POST /api/v1/auth/register`.
- Buyer login: `POST /api/v1/auth/login`.
- SQLAlchemy user model and database session foundation.
- Argon2 password hashing through pwdlib.
- Signed JWT access tokens.
- Automated API tests using an isolated in-memory SQLite database.

New accounts are created with the `buyer` role. Seller privileges must only be granted after a separate seller application and review workflow; clients cannot choose their own role during registration.

## Development

Use Python 3.12 or newer.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

API documentation is available at `/api/v1/docs`.

## Tests

```bash
pytest -q
```

## Important production prerequisites

- Set a long, randomly generated `JWT_SECRET_KEY` outside source control.
- Configure a managed PostgreSQL database and `DATABASE_URL`.
- Add Alembic migrations before production data is created.
- Add rate limiting, email verification, password reset, refresh-token/session revocation, and abuse monitoring before public account registration.
- Configure trusted CORS origins for the actual frontend domain.
- Do not deploy this API publicly until security review and production configuration are complete.
