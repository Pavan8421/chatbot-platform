# Chatbot Platform

Minimal SaaS-style chatbot platform (assignment MVP).

## Docs

- [System design](docs/Chatbot_Platform_System_Design.md)
- [Implementation plan](docs/Chatbot_Platform_Implementation.md)
- [Assignment](docs/assignment.md)

## Quick start (Phase 0 backend)

### 1. Infrastructure (Postgres + Redis)

```powershell
docker compose up -d
```

### 2. Backend API

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 --no-proxy-headers
```

Tables are created on startup (`Base.metadata.create_all`). No Alembic.

- Health: http://localhost:8000/api/v1/health
- Docs: http://localhost:8000/docs

See [backend/README.md](backend/README.md) for details.

## Frontend

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

App: http://localhost:5173 — see [frontend/README.md](frontend/README.md).
