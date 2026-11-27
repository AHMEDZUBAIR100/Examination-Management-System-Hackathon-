# Examination Management System — Backend

FastAPI + SQLAlchemy backend service with SQLite in WAL mode, strict RBAC, and JWT authentication.

## Environment & JWT Configuration

To prevent insecure production deployments, the backend implements a **fail-closed** security model:

1. **Explicit Development Mode**:
   Local developers can run with the convenience fallback secret only by explicitly setting:
   ```bash
   export ENVIRONMENT=development
   ```
   Or creating a `.env` file from `.env.example`:
   ```bash
   cp .env.example .env
   ```

2. **Production & Staging Mode**:
   In any non-development environment (e.g. `ENVIRONMENT=production`), a secure `SECRET_KEY` of at least 32 characters is **strictly required**. The application startup fails with a `RuntimeError` if:
   - `SECRET_KEY` is not provided.
   - `SECRET_KEY` is shorter than 32 characters.
   - `SECRET_KEY` uses the known development fallback secret.

3. **Fail-Closed on Unset Environment**:
   If neither `ENVIRONMENT` nor `ENV` is specified, the server will **not** assume development mode. It will terminate immediately on startup with a configuration error.

## Running Locally

```bash
# 1. Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start local development server with explicit development mode
ENVIRONMENT=development uvicorn main:app --reload --port 8000
```
