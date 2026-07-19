# Chatbot Platform - Implementation Plan

Module-by-module build plan for backend and frontend, aligned with
[Chatbot_Platform_System_Design.md](./Chatbot_Platform_System_Design.md).

**How to use this doc**

- Work **one module at a time**, in the order below.
- For each backend module: implement **endpoint by endpoint** (schema → model/repo if needed → service → endpoint → unit test when listed → smoke check).
- Frontend follows after the related backend endpoints are ready (or stub with mocks only if blocked).
- Do not start the next module until the current module’s checklist is done.

------------------------------------------------------------------------

## Build order (overview)

| Phase | Module                         | Backend focus                         | Frontend focus                    |
| ----- | ------------------------------ | ------------------------------------- | --------------------------------- |
| 0     | Project scaffolding            | Venv, App, Docker, DB, Redis          | Vite app, Tailwind, router shell  |
| 1     | Auth                           | Register → Login → Me → Refresh → Logout | Login/Register, token handling |
| 2     | Projects                       | List → Create → Get → Update → Delete | Project list + CRUD UI            |
| 3     | Prompts                        | Get → Put                             | Prompt editor on project          |
| 4     | Conversations                  | List → Create → Get → Delete          | Conversation sidebar              |
| 5     | Messages                       | Cursor-paginated Get                  | Message list + load more          |
| 6     | Chat                           | Post chat                             | Chat input + send flow            |
| 7     | Project files (good-to-have)   | List → Upload → Delete                | File upload UI                    |
| 8     | Conversation files (optional)  | List → Upload → Delete                | Attach files in chat              |
| 9     | Cross-cutting polish           | Rate limit, cache, errors             | Loading/error UX, README, demo    |

------------------------------------------------------------------------

## Conventions (every backend endpoint)

For each endpoint, follow this sequence:

1. **Schema** — request/response Pydantic models in `schemas/`
2. **Model** — SQLAlchemy model if new tables/columns are needed; sync Postgres (`create_all` for new tables, or manual `ALTER` / DB reset for changes)
3. **Repository** — DB query methods only
4. **Service** — business logic, ownership, cache, rate-limit hooks
5. **Endpoint** — thin HTTP handler in `api/endpoints/`
6. **Wire** — register router in `api/router.py` if new
7. **Unit test** — when the module includes service tests
8. **Smoke** — call with curl/Postman (or frontend) before moving on

Request flow reminder:

``` text
Endpoint → Service → Repository → PostgreSQL
                ↘ Redis / OpenAI
```

Base path: `/api/v1`

------------------------------------------------------------------------

## Phase 0 — Scaffolding

### Backend

- [x] Create Python virtual environment **before** installing deps:
  - `cd backend` (or repo root, if backend deps live there)
  - `python -m venv .venv`
  - Activate: Windows PowerShell → `.\.venv\Scripts\Activate.ps1` · macOS/Linux → `source .venv/bin/activate`
- [x] Create `backend/` package layout (`app/api`, `models`, `schemas`, `repositories`, `services`, `core`, `db`, `middleware`, `main.py`)
- [x] `requirements.txt` / poetry + `.env.example`
- [x] With venv active: `pip install -r requirements.txt`
- [x] `core/config.py` — env settings (DB, Redis, JWT secrets, OpenAI key, token TTLs)
- [x] `db/session.py`, `db/base.py`, `db/redis.py`
- [x] `core/security.py` stubs (hash/verify, JWT create/decode)
- [x] `core/exceptions.py` + exception handlers in `main.py`
- [x] `api/deps.py` — `get_db`, `get_redis` (auth dep later)
- [x] `api/router.py` + health check `GET /api/v1/health`
- [x] Schema bootstrap via SQLAlchemy `create_all()` on startup (no Alembic)
- [x] Docker Compose: Postgres + Redis (+ API optional)

### Frontend

- [x] Vite + React app under `frontend/`
- [x] Tailwind + shadcn/ui setup
- [x] React Router shell (`/login`, `/register`, `/` protected placeholder)
- [x] Axios instance + React Query provider
- [x] Zustand auth store stub (access token in memory)
- [x] Basic layout (auth layout + app layout)

### Done when

Venv is active and deps install cleanly; health endpoint returns OK; frontend loads empty shell; Postgres and Redis reachable.

------------------------------------------------------------------------

## Phase 1 — Auth

### Backend — models & shared pieces (once)

- [x] Models: `users`, `refresh_tokens` (tables via `create_all` on startup)
- [x] `repositories/user_repository.py`
- [x] `repositories/refresh_token_repository.py`
- [x] `services/auth_service.py`
- [x] `schemas/auth.py`
- [x] `api/deps.py` — `get_current_user` (Bearer access token)
- [ ] Rate limit hooks for auth routes (can be stubbed then tightened in Phase 9)

### Backend — endpoint by endpoint

#### 1.1 `POST /auth/register`

- [x] Schema: name, email, password → user + tokens response
- [x] Service: hash password, create user, issue access + refresh
- [x] Endpoint
- [x] Smoke: register returns access token; user row in DB; refresh stored hashed

#### 1.2 `POST /auth/login`

- [x] Schema: email, password
- [x] Service: verify credentials, issue tokens
- [x] Endpoint
- [x] Smoke: wrong password → 401; success → tokens

#### 1.3 `GET /auth/me`

- [x] Requires `get_current_user`
- [x] Endpoint returns current user profile
- [x] Smoke: with access token → user; without → 401

#### 1.4 `POST /auth/refresh`

- [x] Schema / cookie or body for refresh token
- [x] Service: validate, revoke old, rotate, issue new pair
- [x] Endpoint
- [x] Smoke: refresh works; old refresh rejected after rotation

#### 1.5 `POST /auth/logout`

- [x] Service: revoke refresh (DB + Redis revoke list if enabled)
- [x] Endpoint
- [x] Smoke: after logout, refresh fails

### Backend — unit tests

- [x] `test_auth_service.py` — register/login helpers, refresh rotation, logout revoke

### Frontend — Auth module

- [x] `api/auth.js` — register, login, refresh, logout, me
- [x] Axios interceptor: attach access token; on 401 try refresh once
- [x] Pages: `Login`, `Register`
- [x] Protected route wrapper (redirect if no session)
- [x] Store: set/clear access token; load `me` on app start via refresh if cookie/session exists

### Done when

Full auth cycle works from UI: register → login → me → refresh → logout.

------------------------------------------------------------------------

## Phase 2 — Projects

### Backend — shared pieces

- [x] Model: `projects` (table via `create_all` / manual Postgres sync)
- [x] `schemas/project.py`
- [x] `repositories/project_repository.py`
- [x] `services/project_service.py` (ownership on every op)
- [ ] Optional: create default empty prompt row on project create (or lazy in Phase 3)

### Backend — endpoint by endpoint

#### 2.1 `GET /projects`

- [x] List projects for current user only
- [x] Smoke: user A does not see user B projects

#### 2.2 `POST /projects`

- [x] Body: name, description
- [x] Smoke: created project has `user_id` = current user

#### 2.3 `GET /projects/{projectId}`

- [x] Ownership check → 404/403 if not owner
- [x] Smoke: other user’s id fails

#### 2.4 `PUT /projects/{projectId}`

- [x] Update name/description
- [x] Smoke: owner ok; non-owner fails

#### 2.5 `DELETE /projects/{projectId}`

- [x] Delete (cascade strategy: DB cascades or explicit)
- [x] Smoke: deleted project gone from list

### Frontend — Projects module

- [ ] `api/projects.js`
- [ ] Page: project list
- [ ] Create project form/modal
- [ ] Project detail route `/projects/:projectId`
- [ ] Edit + delete actions

### Done when

Authenticated user can CRUD their own projects from the UI.

------------------------------------------------------------------------

## Phase 3 — Prompts

### Backend — shared pieces

- [ ] Model: `prompts` with `UNIQUE(project_id)` (table via `create_all` / manual Postgres sync)
- [ ] `schemas/prompt.py`
- [ ] `repositories/prompt_repository.py`
- [ ] `services/prompt_service.py` (+ invalidate Redis prompt cache on write)

### Backend — endpoint by endpoint

#### 3.1 `GET /projects/{projectId}/prompt`

- [ ] Ownership via project
- [ ] Return system_prompt, model, temperature (create default if missing, if that was the chosen approach)
- [ ] Smoke: owner gets prompt; non-owner fails

#### 3.2 `PUT /projects/{projectId}/prompt`

- [ ] Upsert prompt fields
- [ ] Cache invalidate
- [ ] Smoke: GET reflects update

### Frontend — Prompts module

- [ ] Prompt editor on project detail (textarea + model/temperature if exposed)
- [ ] Save calls PUT; load calls GET

### Done when

User can view and save a system prompt for a project.

------------------------------------------------------------------------

## Phase 4 — Conversations

### Backend — shared pieces

- [ ] Model: `conversations` (table via `create_all` / manual Postgres sync)
- [ ] `schemas/conversation.py`
- [ ] `repositories/conversation_repository.py`
- [ ] `services/conversation_service.py` (ownership via project)

### Backend — endpoint by endpoint

#### 4.1 `GET /projects/{projectId}/conversations`

- [ ] List conversations for project
- [ ] Smoke: scoped to project + owner

#### 4.2 `POST /projects/{projectId}/conversations`

- [ ] Body: title (optional/default)
- [ ] Smoke: conversation appears in list

#### 4.3 `GET /conversations/{conversationId}`

- [ ] Ownership via conversation → project → user
- [ ] Smoke: non-owner fails

#### 4.4 `DELETE /conversations/{conversationId}`

- [ ] Delete conversation (+ messages cascade)
- [ ] Smoke: removed from list

### Frontend — Conversations module

- [ ] Conversation list in project view (sidebar)
- [ ] New conversation action
- [ ] Select conversation → navigate to chat view shell
- [ ] Delete conversation

### Done when

User can create/list/open/delete conversations under a project.

------------------------------------------------------------------------

## Phase 5 — Messages (cursor pagination)

### Backend — shared pieces

- [ ] Model: `messages` + index `(conversation_id, created_at, id)` (table via `create_all` / manual Postgres sync)
- [ ] `schemas/message.py` — item + `{ items, next_cursor, has_more }`
- [ ] `repositories/message_repository.py` — cursor query
- [ ] `services/message_service.py` — encode/decode cursor, pagination shaping

### Backend — endpoint by endpoint

#### 5.1 `GET /conversations/{conversationId}/messages?cursor=&limit=`

- [ ] Default limit 50, max 100
- [ ] Order `created_at ASC, id ASC`
- [ ] Opaque cursor
- [ ] Ownership check
- [ ] Smoke: empty list; after seeding messages, `next_cursor` / `has_more` behave correctly

### Backend — unit tests

- [ ] `test_message_service.py` — cursor encode/decode, page shaping

### Frontend — Messages module

- [ ] Fetch first page on conversation open
- [ ] Render message list (user / assistant)
- [ ] “Load older” or infinite scroll via `next_cursor` if needed (MVP: first page may be enough if chat always appends)

### Done when

Messages API returns stable cursor pages; UI shows history for a conversation.

------------------------------------------------------------------------

## Phase 6 — Chat

### Backend — shared pieces

- [ ] `schemas/chat.py` — `{ content }` request; assistant message (or pair) response
- [ ] `services/llm/base.py` + `services/llm/openai_responses.py`
- [ ] `services/chat_service.py` — full flow from design doc
- [ ] `services/cache_service.py` — read project/prompt (optional in this phase; harden in Phase 9)
- [ ] Rate limit check on chat (stub or real)

### Backend — endpoint by endpoint

#### 6.1 `POST /conversations/{conversationId}/chat`

- [ ] Validate JWT + ownership + rate limit
- [ ] Save user message
- [ ] Load prompt (+ files if Phase 7/8 done; else prompt + history only)
- [ ] Bounded history window
- [ ] Call OpenAI Responses API
- [ ] Save assistant message
- [ ] Return response
- [ ] Smoke: round-trip message appears in GET messages; errors map to clear HTTP status

### Backend — unit tests

- [ ] `test_chat_service.py` — orchestration with mocked LLM + repos

### Frontend — Chat module

- [ ] Chat input + send button
- [ ] Optimistic user message (optional) or wait for response
- [ ] Append assistant reply to list
- [ ] Loading and error states
- [ ] Disable send while in flight

### Done when

End-to-end chat works against OpenAI for an owned conversation.

------------------------------------------------------------------------

## Phase 7 — Project files (good-to-have)

### Backend — shared pieces

- [ ] Model: `project_files` (table via `create_all` / manual Postgres sync)
- [ ] `schemas/file.py`
- [ ] `repositories/file_repository.py`
- [ ] `services/file_service.py` — upload to OpenAI Files API, store `provider_file_id`
- [ ] Wire files into `chat_service` context
- [ ] Cache invalidate on write
- [ ] Rate limit on upload

### Backend — endpoint by endpoint

#### 7.1 `GET /projects/{projectId}/files`

- [ ] List metadata for owner

#### 7.2 `POST /projects/{projectId}/files`

- [ ] Multipart upload → OpenAI → DB row
- [ ] Smoke: file listed; `provider_file_id` set

#### 7.3 `DELETE /projects/{projectId}/files/{fileId}`

- [ ] Delete provider file (best effort) + DB row
- [ ] Smoke: gone from list; chat no longer includes it

### Frontend — Project files module

- [ ] Upload control on project detail
- [ ] File list + delete

### Done when

Uploaded project files are associated and used (or at least stored) for the project.

------------------------------------------------------------------------

## Phase 8 — Conversation files (optional)

Same pattern as Phase 7, scoped to conversation:

### Backend — endpoint by endpoint

#### 8.1 `GET /conversations/{conversationId}/files`
#### 8.2 `POST /conversations/{conversationId}/files`
#### 8.3 `DELETE /conversations/{conversationId}/files/{fileId}`

### Frontend

- [ ] Attach files within conversation/chat view

Skip this phase if time is tight; project files alone satisfy the assignment good-to-have.

------------------------------------------------------------------------

## Phase 9 — Cross-cutting polish

### Backend

- [ ] `middleware/rate_limit.py` + `rate_limit_service.py` — auth, chat, uploads
- [ ] Redis hot cache for project/prompt (and short TTL file lists)
- [ ] Refresh token revoke list in Redis
- [ ] Consistent error bodies (validation, 401, 403/404 ownership, 429, 503 provider)
- [ ] `test_rate_limit_service.py`
- [ ] OpenAI timeouts / safe retries where appropriate

### Frontend

- [ ] Global error toasts / inline errors
- [ ] Empty states (no projects, no conversations)
- [ ] Loading skeletons where useful
- [ ] Confirm delete dialogs

### Deliverables

- [ ] Root `README.md` — run instructions (Compose, env vars, migrate, start API + UI)
- [ ] Confirm design doc linked from README
- [ ] Public demo host + demo recording

### Done when

Assignment deliverables are met; core flows are stable under light concurrent use.

------------------------------------------------------------------------

## Suggested frontend page map

| Route                         | Phase | Purpose                          |
| ----------------------------- | ----- | -------------------------------- |
| `/login`                      | 1     | Login                            |
| `/register`                   | 1     | Register                         |
| `/projects`                   | 2     | Project list                     |
| `/projects/:projectId`        | 2–3,7 | Detail, prompt, files            |
| `/projects/:projectId/chat/:conversationId` | 4–6,8 | Chat + messages        |

------------------------------------------------------------------------

## Per-endpoint backend checklist (copy/paste)

Use when implementing any single endpoint:

``` text
[ ] schemas updated
[ ] model + Postgres sync (if needed)
[ ] repository method(s)
[ ] service method (ownership + side effects)
[ ] endpoint handler
[ ] router registered
[ ] unit test (if service logic in this change)
[ ] smoke tested with auth header
```

------------------------------------------------------------------------

## Out of scope for MVP (see design Future Improvements)

- Streaming (SSE)
- Prompt versioning
- Token analytics
- Background file processing
- Integration/API test suite
- Full CI/CD pipeline
