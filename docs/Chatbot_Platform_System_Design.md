# Chatbot Platform - System Design

## Overview

A SaaS-style chatbot platform where:

- A **User** can create multiple **Projects** (agents).
- Each **Project** contains:
  - One System Prompt (1:1 with project)
  - Shared Project Files
  - Multiple Conversations
- Each **Conversation** contains:
  - Conversation-specific Files
  - Messages (cursor-paginated)

This design supports persistent project knowledge and temporary
conversation context.

------------------------------------------------------------------------

## Tech Stack

| Layer            | Technology                          |
| ---------------- | ----------------------------------- |
| Frontend         | React + Vite                        |
| UI               | Tailwind CSS + shadcn/ui            |
| Routing          | React Router                        |
| State            | Zustand                             |
| API              | Axios + React Query                 |
| Backend          | FastAPI                             |
| Database         | PostgreSQL                          |
| Cache / Limits   | Redis                               |
| ORM              | SQLAlchemy                          |
| Authentication   | JWT (access + refresh) + bcrypt     |
| LLM              | OpenAI Responses API                |

------------------------------------------------------------------------

## High-Level Architecture

``` text
React
   |
Axios / React Query
   |
FastAPI Backend
   |-----------|-------------|
PostgreSQL   Redis    OpenAI Responses API
             (cache,
              rate limits,
              refresh revoke)
```

## Frontend Structure

``` text
frontend/src
├── api
├── components
├── pages
├── hooks
├── store
├── layouts
├── utils
├── App.jsx
└── main.jsx
```

## Backend Structure

Layered layout: **endpoints → services → repositories → database**.

``` text
backend/app
├── api/
│   ├── deps.py                      # auth, db, redis dependencies
│   ├── router.py                    # mount /api/v1 routers
│   └── endpoints/
│       ├── auth.py
│       ├── projects.py
│       ├── prompts.py
│       ├── project_files.py
│       ├── conversations.py
│       ├── messages.py
│       ├── conversation_files.py
│       └── chat.py
├── models/                          # SQLAlchemy ORM
│   ├── user.py
│   ├── refresh_token.py
│   ├── project.py
│   ├── prompt.py
│   ├── project_file.py
│   ├── conversation.py
│   ├── conversation_file.py
│   └── message.py
├── schemas/                         # Pydantic request/response DTOs
│   ├── auth.py
│   ├── project.py
│   ├── prompt.py
│   ├── file.py
│   ├── conversation.py
│   ├── message.py
│   └── chat.py
├── repositories/                    # DB access only (queries, no business rules)
│   ├── user_repository.py
│   ├── refresh_token_repository.py
│   ├── project_repository.py
│   ├── prompt_repository.py
│   ├── file_repository.py
│   ├── conversation_repository.py
│   └── message_repository.py
├── services/                        # business logic; orchestrates repos + Redis + LLM
│   ├── auth_service.py
│   ├── project_service.py
│   ├── prompt_service.py
│   ├── file_service.py
│   ├── conversation_service.py
│   ├── message_service.py           # includes cursor encode/decode for pagination
│   ├── chat_service.py
│   ├── cache_service.py
│   ├── rate_limit_service.py
│   └── llm/
│       ├── base.py                  # provider abstraction
│       └── openai_responses.py
├── core/                            # config & security helpers
│   ├── config.py
│   ├── security.py                  # password hash, JWT create/decode
│   └── exceptions.py
├── db/
│   ├── base.py
│   ├── session.py
│   └── redis.py
├── middleware/
│   └── rate_limit.py                # HTTP rate limiting; counters via Redis / rate_limit_service
└── main.py
```

### Layer responsibilities

| Layer            | Responsibility                                      | Does not                         |
| ---------------- | --------------------------------------------------- | -------------------------------- |
| endpoints        | HTTP in/out, status codes, call services            | SQL, OpenAI, business rules      |
| schemas          | Validate / serialize payloads                       | Talk to DB                       |
| services         | Auth, ownership, chat flow, cache, rate limits      | Raw query sprawl                 |
| repositories     | CRUD / queries via SQLAlchemy                       | JWT, Redis policy, HTTP          |
| models           | Table mapping                                       | API shapes                       |

Request flow:

``` text
Endpoint → Service → Repository → PostgreSQL
                ↘ Redis / OpenAI
```

Also at repo root (outside `app/`): Docker Compose for Postgres + Redis.

**Schema management:** no Alembic. Tables are created with SQLAlchemy `Base.metadata.create_all()` on API startup. Schema changes = update models (+ schemas) and either alter Postgres manually or reset the DB volume for local/dev.

### Testing

MVP scope: **unit tests only** (faster to implement; mock repos, Redis, and OpenAI at the service boundary). Integration/API tests are deferred.

``` text
backend/tests/
├── unit/
│   └── services/
│       ├── test_auth_service.py
│       ├── test_message_service.py      # cursor encode/decode, pagination
│       ├── test_rate_limit_service.py
│       └── test_chat_service.py         # OpenAI + repos mocked
└── conftest.py                          # shared fixtures / mocks
```

| Kind | Tooling | Focus |
| ---- | ------- | ----- |
| Unit | pytest  | Services: auth, cursor, rate limit, chat orchestration |

Priority coverage:

1. Auth service — register/login helpers, refresh rotation, logout revoke logic
2. Message service — cursor encode/decode, pagination shaping
3. Chat service — orchestration with mocked LLM + repositories
4. Rate limit service — over-limit decision

LLM and Redis collaborators are mocked in unit tests. Route wiring and ownership can be smoke-checked manually until integration tests are added.

## Entity Relationship

``` text
User
├── Refresh Tokens
└── Project
    ├── Prompt (1:1)
    ├── Project Files
    ├── Conversation
    │   ├── Conversation Files
    │   └── Messages
    └── Conversation ...
```

## Database

### users

``` sql
id, name, email, password_hash, created_at, updated_at
```

### refresh_tokens

``` sql
id, user_id, token_hash, expires_at, revoked_at, created_at
```

- Refresh tokens are stored hashed (never plaintext).
- On logout or rotation, the previous token is revoked.
- Optional fast-path revoke list also kept in Redis.

### projects

``` sql
id, user_id, name, description, created_at, updated_at
```

### prompts

``` sql
id, project_id, system_prompt, model, temperature
```

- `UNIQUE(project_id)` — one system prompt per project.

### project_files

``` sql
id, project_id, provider_file_id, filename, mime_type, size
```

### conversations

``` sql
id, project_id, title, created_at, updated_at
```

### conversation_files

``` sql
id, conversation_id, provider_file_id, filename, mime_type, size
```

### messages

``` sql
id, conversation_id, role, content, token_usage, created_at
```

- Indexed on `(conversation_id, created_at, id)` for cursor pagination.

------------------------------------------------------------------------

## Authentication (Access + Refresh JWT)

| Token          | Lifetime (typical) | Purpose                          | Client storage              |
| -------------- | ------------------ | -------------------------------- | --------------------------- |
| Access token   | ~15 minutes        | Authorize API requests           | Memory (preferred)          |
| Refresh token  | ~7–30 days         | Issue new access tokens          | httpOnly cookie (preferred) |

### Auth flow

1. `POST /auth/register` or `POST /auth/login` → returns access token + sets/returns refresh token.
2. API calls send `Authorization: Bearer <access_token>`.
3. On `401` (expired access), client calls `POST /auth/refresh` with refresh token.
4. Server validates refresh token (DB + optional Redis revoke check), rotates it, returns new access (+ new refresh).
5. `POST /auth/logout` revokes the refresh token (DB + Redis).

------------------------------------------------------------------------

## Redis

Redis is used for hot-path concerns, not as the source of truth for domain data.

| Use                    | Key idea                                      |
| ---------------------- | --------------------------------------------- |
| Rate limiting          | Sliding window / token bucket counters        |
| Refresh token revoke   | Fast lookup of revoked/rotated token IDs      |
| Hot read cache         | Project + prompt by `project_id`              |
| File metadata cache    | Project / conversation file lists (short TTL) |

**Not cached:** full message history (Postgres is source of truth), LLM chat responses (user-specific, high stale risk).

Cache invalidation on project/prompt/file writes.

------------------------------------------------------------------------

## Rate Limiting

Applied via FastAPI middleware / dependencies, backed by Redis.

| Scope                         | Limit focus        | Why                          |
| ----------------------------- | ------------------ | ---------------------------- |
| `POST /auth/login`            | Per IP             | Brute-force protection       |
| `POST /auth/register`         | Per IP             | Abuse / spam accounts        |
| `POST /auth/refresh`          | Per IP / user      | Token abuse                  |
| `POST .../chat`               | Per user           | LLM cost + fairness          |
| File upload endpoints         | Per user           | Bandwidth / provider quotas  |

Exceeded limits return `429 Too Many Requests` with a clear error body.

------------------------------------------------------------------------

## API Design

Base path: `/api/v1`

### Auth

``` http
POST /auth/register
POST /auth/login
POST /auth/refresh
POST /auth/logout
GET  /auth/me
```

### Projects

``` http
GET    /projects
POST   /projects
GET    /projects/{projectId}
PUT    /projects/{projectId}
DELETE /projects/{projectId}
```

All project-scoped routes verify ownership (`project.user_id == current_user.id`).

### Prompt

``` http
GET /projects/{projectId}/prompt
PUT /projects/{projectId}/prompt
```

### Project Files

``` http
GET    /projects/{projectId}/files
POST   /projects/{projectId}/files
DELETE /projects/{projectId}/files/{fileId}
```

### Conversations

``` http
GET    /projects/{projectId}/conversations
POST   /projects/{projectId}/conversations
GET    /conversations/{conversationId}
DELETE /conversations/{conversationId}
```

Conversation routes verify ownership via `conversation → project → user`.

### Conversation Messages (cursor pagination)

``` http
GET /conversations/{conversationId}/messages?cursor=<opaque>&limit=50
```

Response shape:

``` json
{
  "items": [ { "id": "...", "role": "user", "content": "...", "created_at": "..." } ],
  "next_cursor": "<opaque-or-null>",
  "has_more": true
}
```

- Cursor is opaque (e.g. base64 of `created_at` + `id`).
- Default `limit` 50 (max capped, e.g. 100).
- Ordered by `created_at ASC, id ASC` for stable chat UI loading.
- Prefer cursor over `OFFSET` for large threads.

### Conversation Files

``` http
GET    /conversations/{conversationId}/files
POST   /conversations/{conversationId}/files
DELETE /conversations/{conversationId}/files/{fileId}
```

### Chat

``` http
POST /conversations/{conversationId}/chat
```

Request (example):

``` json
{ "content": "Hello" }
```

Flow:

1. Validate JWT (access token) + ownership + rate limit.
2. Save user message.
3. Load project prompt (Redis cache → Postgres).
4. Load project files + conversation files.
5. Load recent conversation history (bounded window for LLM context).
6. Call OpenAI Responses API (attach `provider_file_id`s as needed).
7. Save assistant response.
8. Return response.

------------------------------------------------------------------------

## Chat Flow

``` text
Receive Request
    |
Validate Access JWT
    |
Rate Limit Check (Redis)
    |
Load Conversation + Ownership
    |
Load Project
    |-- Prompt (cache)
    |-- Project Files
    |-- Conversation Files
    |-- History (bounded)
    |
Build LLM Context
    |
OpenAI Responses API
    |
Save Response
    |
Return Response
```

------------------------------------------------------------------------

## Security

- Access + refresh JWT with rotation and logout revoke
- bcrypt password hashing
- Ownership validation on every project / conversation / file / message route
- Pydantic request validation
- SQLAlchemy ORM (parameterized queries)
- Redis-backed rate limiting on auth, chat, and uploads
- Refresh tokens stored hashed in Postgres

## Scalability & Performance

- Stateless API servers (JWT access tokens)
- Redis for rate limits and hot reads
- Cursor-based message pagination (no large `OFFSET`)
- Bounded history window for LLM calls
- Service layer + LLM provider abstraction
- React Query client caching
- Docker-ready (API, Postgres, Redis)

## Reliability

- Map provider / validation / not-found / ownership errors to clear HTTP statuses
- Timeouts and retries (with backoff) on OpenAI calls where safe
- Graceful `429` / `503` responses under load or provider failure

## Future Improvements

- Streaming responses (SSE)
- Prompt versioning
- Token analytics
- Background file processing
- Integration / API tests (auth routes, ownership, cursor pagination, `429`)
- CI/CD (run pytest in pipeline)
