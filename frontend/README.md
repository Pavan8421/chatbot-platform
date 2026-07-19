# Frontend (Phase 0)

## Setup

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

App: http://localhost:5173

Vite proxies `/api` → `http://127.0.0.1:8000`. Start the backend and Docker (Postgres/Redis) for the home health check.

## Phase 0 notes

- Routes: `/login`, `/register`, `/` (protected)
- Auth store: access token in memory (Zustand)
- Login/Register forms are shells; use **Continue as guest (dev)** to open the protected home
- shadcn-style primitives live under `src/components/ui` (Button, Input, Label)
