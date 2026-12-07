# ChatUp API

Base URL: `http://127.0.0.1:8000`

**Auth:** header-based. Every endpoint except `POST /api/auth/login` and
`GET /api/health` requires an `X-User-Id` header. A missing/empty header
returns `401`.

Example responses below were captured from a live run (user `postman_demo`).

---

## 1. Health check

```
GET /api/health
```

**Response** `200 OK`

```json
{ "status": "ok" }
```

---

## 2. Login (ensure user + default thread)

Creates the user if missing and a default thread, then returns the user.

```
POST /api/auth/login
Content-Type: application/json
```

**Request body**

```json
{ "user_id": "postman_demo", "display_name": "Postman Demo" }
```

**Response** `200 OK`

```json
{ "user_id": "postman_demo", "display_name": "Postman Demo" }
```

---

## 3. Create thread

```
POST /api/threads/
Content-Type: application/json
X-User-Id: postman_demo
```

**Request body**

```json
{ "title": "Demo thread" }
```

**Response** `201 Created`

```json
{
  "thread_id": "postman_demo:486cb831-142e-4345-9939-71a67df831cc",
  "title": "Demo thread",
  "created_at": "2026-12-07T14:53:42.921217Z",
  "updated_at": "2026-12-07T14:53:42.921217Z"
}
```

---

## 4. List threads

```
GET /api/threads/
X-User-Id: postman_demo
```

**Response** `200 OK`

```json
[
  {
    "thread_id": "postman_demo:486cb831-142e-4345-9939-71a67df831cc",
    "title": "Demo thread",
    "created_at": "2026-12-07T14:53:42.921217Z",
    "updated_at": "2026-12-07T14:53:42.921217Z"
  },
  {
    "thread_id": "postman_demo-default-thread",
    "title": "Main chat",
    "created_at": "2026-12-07T14:53:42.903674Z",
    "updated_at": "2026-12-07T14:53:42.903674Z"
  }
]
```

---

## 5. Rename thread

```
PATCH /api/threads/{thread_id}
Content-Type: application/json
X-User-Id: postman_demo
```

**Request body**

```json
{ "title": "Demo thread (renamed)" }
```

**Response** `200 OK`

```json
{
  "thread_id": "postman_demo:486cb831-142e-4345-9939-71a67df831cc",
  "title": "Demo thread (renamed)",
  "created_at": "2026-12-07T14:53:42.921217Z",
  "updated_at": "2026-12-07T14:53:42.970953Z"
}
```

---

## 6. Chat in thread

Runs one agent turn; history is persisted per thread by the PostgresSaver
checkpointer.

```
POST /api/threads/{thread_id}/chat
Content-Type: application/json
X-User-Id: postman_demo
```

**Request body**

```json
{ "message": "Hello! My lucky number is 7. Reply with just OK." }
```

**Response** `200 OK`

```json
{
  "reply": "OK",
  "thread_id": "postman_demo:486cb831-142e-4345-9939-71a67df831cc"
}
```

---

## 7. List thread messages

Returns the thread's persisted conversation.

```
GET /api/threads/{thread_id}/messages
X-User-Id: postman_demo
```

**Response** `200 OK`

```json
{
  "thread_id": "postman_demo:486cb831-142e-4345-9939-71a67df831cc",
  "messages": [
    { "role": "user", "content": "Hello! My lucky number is 7. Reply with just OK." },
    { "role": "assistant", "content": "OK" }
  ]
}
```

---

## 8. List memory

```
GET /api/memory/
X-User-Id: postman_demo
```

**Response** `200 OK`

```json
{ "semantic": [], "episodic": [], "profile": [], "procedural": [] }
```

---

## Common error responses

| Status | When | Body |
|--------|------|------|
| `401 Unauthorized` | Missing/empty `X-User-Id` header | `{ "detail": "Missing X-User-Id header." }` |
| `404 Not Found` | Thread doesn't exist or isn't owned by the user | `{ "detail": "Thread not found for user." }` |
| `422 Unprocessable Entity` | Blank title on create/rename | `{ "detail": [ ... "Title cannot be empty." ... ] }` |
