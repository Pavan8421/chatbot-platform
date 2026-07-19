# Backend (Phase 0)

## Prerequisites

- Python 3.11+ (3.14 works if dependencies install)
- Docker Desktop (for Postgres + Redis)

## Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

From repo root, start infrastructure:

```powershell
docker compose up -d
```

Tables are created automatically on API startup via SQLAlchemy `create_all()` (no Alembic).  
When the schema changes later: update models, then either alter Postgres manually or reset the DB volume and restart.

## Run API

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Health check: [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)

API docs: [http://localhost:8000/docs](http://localhost:8000/docs)
