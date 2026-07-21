# Chatbot Platform — System Design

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

This design supports reusable project knowledge, conversation-specific
context, persistent chat history, and strict ownership boundaries between
users.

**Production application:** [https://chat-platform.up.railway.app](https://chat-platform.up.railway.app)

### Design goals

- Keep HTTP, business, persistence, and provider concerns separated.
- Treat PostgreSQL as the source of truth and Redis as an optional hot-path
  dependency.
- Keep API instances stateless so they can scale horizontally.
- Protect credentials, tokens, user data, and provider costs.
- Degrade safely when Redis or OpenAI is unavailable.

------------------------------------------------------------------------

## Tech Stack

| Layer          | Technology                                      |
| -------------- | ----------------------------------------------- |
| Frontend       | React 19 + Vite                                 |
| UI             | Tailwind CSS + shadcn/ui                        |
| Routing        | React Router                                    |
| Client state   | Zustand                                         |
| Server state   | React Query                                     |
| HTTP client    | Axios                                           |
| Backend        | FastAPI + Uvicorn                               |
| Validation     | Pydantic                                        |
| Database / ORM | PostgreSQL + SQLAlchemy                         |
| Cache / limits | Redis                                           |
| Authentication | JWT access/refresh tokens + bcrypt              |
| AI provider    | OpenAI Responses API and OpenAI Files API       |
| Hosting        | Railway frontend, API, PostgreSQL, and Redis     |

------------------------------------------------------------------------

## High-Level Architecture

``` text
React
   |
Axios / React Query
   |
FastAPI Backend
   |-----------|-------------------|
PostgreSQL   Redis         OpenAI Responses + Files
             (cache,
              rate limits)
```

### Backend architecture diagram

![Backend architecture diagram](images/system_architecture.png)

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
│       ├── chat.py
│       └── health.py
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
│   ├── chat.py
│   └── error.py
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
│       ├── openai_responses.py
│       ├── openai_files.py
│       └── retry.py
├── core/                            # config, security, logging, errors
│   ├── config.py
│   ├── security.py                  # password hash, JWT create/decode
│   ├── exceptions.py
│   ├── error_handlers.py
│   ├── logging.py
│   ├── request_context.py
│   └── client_ip.py
├── db/
│   ├── base.py
│   ├── session.py
│   └── redis.py
├── middleware/
│   ├── request_id.py
│   └── error_boundary.py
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

### Testing

The automated suite focuses on unit and lightweight API behavior tests. Repositories,
Redis, OpenAI, and HTTP clients are mocked at their boundaries.

``` text
backend/tests/unit/
├── services/
│   ├── test_auth_service.py
│   ├── test_chat_service.py
│   ├── test_file_service.py
│   ├── test_message_service.py
│   ├── test_openai_retries.py
│   └── test_rate_limit_service.py
├── test_auth_rate_limiting.py
├── test_client_ip.py
├── test_error_handlers.py
├── test_logging_and_request_id.py
└── test_timeouts.py
```

| Kind                | Tooling              | Focus                                      |
| ------------------- | -------------------- | ------------------------------------------ |
| Backend unit/API    | pytest + TestClient  | Services, middleware, errors, retries      |
| Frontend validation | Oxlint + Vite build  | Static analysis and production compilation |

Priority coverage:

1. Auth service — register/login helpers, refresh rotation, logout revoke logic
2. Message service — cursor encode/decode, pagination shaping
3. Chat service — orchestration with mocked LLM + repositories
4. Rate limiting — atomic counters, privacy-safe keys, and retry timing
5. Cross-cutting behavior — request IDs, safe errors, and dependency timeouts

LLM and Redis collaborators are mocked in unit tests. Route wiring and ownership can be smoke-checked manually until integration tests are added.

## Entity Relationship

### ER diagram

![Entity relationship diagram](images/er_diagram.png)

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
id, project_id, provider_file_id, filename, mime_type, size, created_at
```

### conversations

``` sql
id, project_id, title, created_at, updated_at
```

### conversation_files

``` sql
id, conversation_id, message_id, provider_file_id, filename, mime_type, size,
created_at
```

- `message_id` is nullable. It associates an uploaded conversation file with
  the user message that used it.
- Deleting a message sets `message_id` to `NULL`; deleting the conversation
  cascades to its files.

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
4. Server validates the hashed refresh-token record in PostgreSQL, revokes the
   old record, rotates the token, and returns a new pair.
5. `POST /auth/logout` revokes the refresh-token record and clears the cookie.

Refresh tokens are never stored as plaintext in PostgreSQL. The browser cookie
is HTTP-only, scoped to `/api/v1/auth`, uses `SameSite=Lax`, and is marked
`Secure` outside development.

------------------------------------------------------------------------

## Redis

Redis is used for hot-path concerns, not as the source of truth for domain data.

| Use                 | Key idea                                      |
| ------------------- | --------------------------------------------- |
| Rate limiting       | Atomic fixed-window counters                  |
| Prompt cache        | Prompt by `project_id` with a five-minute TTL |
| File metadata cache | Project/conversation file lists, 60-second TTL |

**Not cached:** full message history (Postgres is source of truth), LLM chat responses (user-specific, high stale risk).

Cache invalidation on project/prompt/file writes.

------------------------------------------------------------------------

## Rate Limiting

Applied explicitly at endpoint/service boundaries and backed by Redis.

| Scope                         | Limit focus        | Why                          |
| ----------------------------- | ------------------ | ---------------------------- |
| `POST /auth/login`            | Per IP             | Brute-force protection       |
| `POST /auth/register`         | Per IP             | Abuse / spam accounts        |
| `POST /auth/refresh`          | Per IP / user      | Token abuse                  |
| `POST .../chat`               | Per user           | LLM cost + fairness          |
| File upload endpoints         | Per user           | Bandwidth / provider quotas  |

The implementation uses an atomic Redis Lua script that increments the counter,
sets or repairs its TTL, and returns the current count and remaining window.
Authentication keys contain an HMAC-SHA256 digest of the client IP rather than
the raw address. Trusted-proxy CIDRs determine when `X-Forwarded-For` may be
used.

Redis errors fail open so a cache outage does not take down authentication or
chat. Exceeded limits return `429 Too Many Requests` with the standard error
body and a `Retry-After` header.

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

## API Error Contract

Application, validation, framework, provider, and unexpected errors use one
client-facing shape:

``` json
{
  "detail": "Request validation failed",
  "code": "validation_error",
  "request_id": "0feef5ad-4e97-4769-8ce6-c13f2922c1b5",
  "errors": [
    {
      "field": "email",
      "message": "Invalid value",
      "type": "value_error"
    }
  ]
}
```

The `errors` array is included only for field-level validation failures.
Validation messages are mapped to safe generic text so submitted credentials
or provider details cannot be reflected accidentally. Provider failures are
reported as a generic temporary-unavailability message. Unhandled exceptions
are logged with a sanitized traceback and returned as a generic `500`.

Relevant response headers:

- `X-Request-ID` on every HTTP response
- `WWW-Authenticate: Bearer` on authentication failures
- `Retry-After` on rate-limit responses

## Observability

`RequestIdMiddleware` accepts a valid caller-provided `X-Request-ID` or
generates a UUID. The ID is stored in an asynchronous `ContextVar`, added to
every response, and injected into logs throughout the request.

Logging supports readable console output locally and JSON output in
production. Structured fields include HTTP method/path/status/duration and
domain context such as user, project, conversation, file, cache, rate-limit,
provider, model, token usage, and retry metadata. Passwords, tokens, API keys,
raw prompts, message contents, and raw auth IP addresses are intentionally not
logged.

## Timeouts and Provider Retries

- PostgreSQL has configurable connection, pool-acquisition, and statement
  timeouts.
- Redis has configurable connection and socket-operation timeouts.
- OpenAI calls have separate connection and operation timeouts.
- Browser requests use separate normal, chat, and upload timeout budgets.
- Database transactions are rolled back before long OpenAI calls, releasing
  checked-out connections while external I/O is in progress.

Only OpenAI **Responses** requests are retried. File upload/delete operations
are not retried because their side effects can be ambiguous.

Responses retries cover connection failures and transient `408`, `409`, `429`,
and `5xx` responses, while respecting OpenAI's `x-should-retry` directive and
`Retry-After` header. Attempts reuse one idempotency key and payload. Backoff
uses exponential caps with equal jitter, defaults to two retries, and is
contained by a cancellable 65-second total deadline. Ambiguous read timeouts
are not retried.

## Production Deployment

``` text
Public Internet
      |
      v
Railway
  |-- Vite static frontend (Caddy)
  |-- FastAPI/Uvicorn web service
  |     |-- private PostgreSQL connection
  |     |-- private Redis connection
  |     `-- HTTPS to OpenAI
  |-- Managed PostgreSQL
  `-- Managed Redis
```

Railway provides TLS and public service domains. Runtime secrets and connection
URLs are stored as platform environment variables. The backend allows only the
configured frontend origin, and production cookies are marked `Secure`.

The health endpoint checks both PostgreSQL and Redis and returns `503` when
either required dependency is unavailable.

------------------------------------------------------------------------

## Security

- Short-lived JWT access tokens and rotating refresh tokens
- HTTP-only, secure production refresh cookie
- bcrypt password hashing and hashed refresh-token persistence
- Ownership validation on every project/conversation/file/message operation
- Pydantic request validation and sanitized error responses
- SQLAlchemy ORM parameterization
- Redis-backed rate limiting on authentication, chat, and uploads
- HMAC-obscured IP rate-limit keys and trusted-proxy validation
- Explicit credentialed CORS origin allowlist
- Request correlation without logging secrets or user message content

## Scalability & Performance

- Stateless API servers (JWT access tokens)
- Redis for rate limits and hot reads
- Cursor-based message pagination (no large `OFFSET`)
- Bounded history window for LLM calls
- Service layer + LLM provider abstraction
- React Query client caching
- Database connections released before long provider calls
- Independently deployable frontend, API, PostgreSQL, and Redis services

## Reliability

- Standard error contract for application, validation, HTTP, and unexpected
  failures
- Configurable database, Redis, OpenAI, and frontend timeouts
- Bounded, idempotent retries only where side effects are safe
- Redis cache and rate-limiter failures degrade safely
- Request IDs connect API responses to structured production logs
- Graceful `429`, `500`, and `503` responses

## Future Improvements

- Streaming responses (SSE)
- Prompt versioning
- Token analytics
- Background file processing
- Integration / API tests (auth routes, ownership, cursor pagination, `429`)
- CI/CD (run pytest in pipeline)
- Alembic database migrations
- Metrics, tracing, dashboards, and alerting
