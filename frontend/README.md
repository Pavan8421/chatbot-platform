# Frontend

## Setup

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

App: http://localhost:5173

Vite proxies `/api` → `http://127.0.0.1:8000`. Start Docker (Postgres/Redis) and the backend first.

## Auth (Phase 1)

- Register / Login → access token in memory (Zustand), refresh token in httpOnly cookie
- App bootstrap calls `/auth/refresh` to restore session
- Axios retries once on `401` via refresh
- Sign out calls `/auth/logout` and clears local session
