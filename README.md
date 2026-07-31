# Chatbot Platform

A full-stack, multi-user platform for creating prompt-driven AI agents and
chatting with them through the OpenAI Responses API.

**Live demo Link:** [https://chat-platform.up.railway.app](https://chat-platform.up.railway.app)

## Features

- User registration, login, logout, access-token refresh, and refresh-token
  rotation using JWT and HTTP-only cookies
- User-owned project/agent CRUD with configurable system prompt, model, and
  temperature
- Project-scoped conversations with persistent, cursor-paginated message
  history
- OpenAI Responses API integration with bounded context history
- Project-level reference files and conversation-level message attachments
  through the OpenAI Files API
- Redis-backed prompt/file caching and fixed-window rate limiting for
  authentication, chat, and uploads
- Consistent API error responses, request IDs, structured logging, dependency
  timeouts, and safe OpenAI retries
- Responsive React interface with loading, empty, and error states

## Architecture

```text
React + Vite
    |
    | Axios / React Query
    v
FastAPI API
    |-------------------|-------------------|
    v                   v                   v
PostgreSQL            Redis         OpenAI Responses
(persistent data)  (cache/limits)     and Files APIs
```

The backend follows a layered structure:

```text
endpoint -> service -> repository -> PostgreSQL
                    \-> Redis / OpenAI
```

See the [system design](docs/Chatbot_Platform_System_Design.md) for request
flows, data modeling, security decisions, and scalability considerations.

## Technology stack

- **Frontend:** React 19, Vite, React Router, React Query, Zustand, Axios,
  Tailwind CSS
- **Backend:** FastAPI, Uvicorn, Pydantic, SQLAlchemy
- **Data:** PostgreSQL, Redis
- **Authentication:** JWT, bcrypt, HTTP-only refresh cookie
- **AI provider:** OpenAI Responses API and Files API
- **Deployment:** Railway
- **Testing:** pytest

## Repository layout

```text
.
|-- backend/
|   |-- app/
|   |   |-- api/           # FastAPI routes and dependencies
|   |   |-- core/          # configuration, security, errors, logging
|   |   |-- db/            # PostgreSQL and Redis clients
|   |   |-- models/        # SQLAlchemy models
|   |   |-- repositories/  # database queries
|   |   |-- schemas/       # request/response models
|   |   `-- services/      # business logic and OpenAI integration
|   `-- tests/
|-- frontend/
|   `-- src/
|       |-- api/
|       |-- components/
|       |-- pages/
|       `-- store/
|-- docs/
`-- docker-compose.yml     # local PostgreSQL and Redis
```

## Local development

### Prerequisites

- Python 3.11+
- Node.js 22+
- Docker Desktop
- An OpenAI API key

### 1. Start PostgreSQL and Redis

From the repository root:

```powershell
docker compose up -d
```

### 2. Configure and run the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

At minimum, replace these values in `backend/.env`:

```env
JWT_SECRET_KEY=<a-long-random-secret>
OPENAI_API_KEY=<your-openai-api-key>
```

Start the API:

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 --no-proxy-headers
```

- API health: [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)
- OpenAPI docs: [http://localhost:8000/docs](http://localhost:8000/docs)

The application creates missing tables at startup with SQLAlchemy
`create_all()`. This MVP does not use Alembic.

### 3. Configure and run the frontend

In a second terminal:

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). During local development,
Vite proxies `/api` requests to `http://127.0.0.1:8000`.

## Configuration

The example environment files document every supported setting:

- [`backend/.env.example`](backend/.env.example): database, Redis, JWT,
  OpenAI, logging, CORS, timeout, proxy, and rate-limit settings
- [`frontend/.env.example`](frontend/.env.example): API URL and browser request
  timeouts

Never commit `.env` files, JWT secrets, database credentials, or OpenAI API
keys. Generate a production JWT secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

## Tests and verification

Run the backend unit tests:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest
```

Verify the frontend:

```powershell
cd frontend
npm run lint
npm run build
```
 
## Production deployment

The demo is deployed on Railway as separate frontend, backend, PostgreSQL, and
Redis services. Important production settings include:

- `APP_ENV=production`
- `DATABASE_URL=postgresql+psycopg://...`
- `REDIS_URL=redis://...`
- `CORS_ORIGINS=<exact frontend origin>`
- `VITE_API_BASE_URL=<public backend URL>/api/v1`

All services should use private networking where available, and secrets should
be configured through the deployment platform rather than committed files.

## Documentation

- [System design](docs/Chatbot_Platform_System_Design.md)
- [Implementation plan](docs/Chatbot_Platform_Implementation.md)
- [Assignment requirements](docs/assignment.md)
- [Backend setup](backend/README.md)
- [Frontend setup](frontend/README.md)
