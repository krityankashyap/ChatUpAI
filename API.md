# ChatUp API

Base URL: `http://127.0.0.1:8000`

**Auth:** header-based. Every endpoint except `POST /api/auth/login` and
`GET /api/health` requires an `X-User-Id` header. A missing/empty header
returns `401`.

Example responses below were captured from a live run (user `md_demo3`).

## Endpoints

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET  | `/api/health` | no | Liveness check |
| POST | `/api/auth/login` | no | Ensure user + default thread |
| GET  | `/api/threads/` | yes | List the user's threads |
| POST | `/api/threads/` | yes | Create a thread |
| PATCH | `/api/threads/{thread_id}` | yes | Rename a thread |
| POST | `/api/threads/{thread_id}/chat` | yes | Send a message, get the reply |
| GET  | `/api/threads/{thread_id}/messages` | yes | Get a thread's messages |
| GET  | `/api/memory/` | yes | All long-term memories, grouped |
| GET  | `/api/memory/{memory_type}` | yes | One memory type |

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
{ "user_id": "md_demo3", "display_name": "MD Demo3" }
```

**Response** `200 OK`

```json
{ "user_id": "md_demo3", "display_name": "MD Demo3" }
```

---

## 3. List threads

```
GET /api/threads/
X-User-Id: md_demo3
```

**Response** `200 OK`

```json
[
  {
    "thread_id": "md_demo3:c787ab7f-8d18-4238-94e1-259a42616dbe",
    "title": "Demo thread",
    "created_at": "2026-12-11T13:36:25.166823Z",
    "updated_at": "2026-12-11T13:36:25.166823Z"
  },
  {
    "thread_id": "md_demo3-default-thread",
    "title": "Main chat",
    "created_at": "2026-12-11T13:36:25.137544Z",
    "updated_at": "2026-12-11T13:36:25.137544Z"
  }
]
```

---

## 4. Create thread

```
POST /api/threads/
Content-Type: application/json
X-User-Id: md_demo3
```

**Request body**

```json
{ "title": "Demo thread" }
```

**Response** `201 Created`

```json
{
  "thread_id": "md_demo3:c787ab7f-8d18-4238-94e1-259a42616dbe",
  "title": "Demo thread",
  "created_at": "2026-12-11T13:36:25.166823Z",
  "updated_at": "2026-12-11T13:36:25.166823Z"
}
```

---

## 5. Rename thread

```
PATCH /api/threads/{thread_id}
Content-Type: application/json
X-User-Id: md_demo3
```

**Request body**

```json
{ "title": "Demo thread (renamed)" }
```

**Response** `200 OK`

```json
{
  "thread_id": "md_demo3:c787ab7f-8d18-4238-94e1-259a42616dbe",
  "title": "Demo thread (renamed)",
  "created_at": "2026-12-11T13:36:25.166823Z",
  "updated_at": "2026-12-11T13:36:25.223765Z"
}
```

---

## 6. Chat in thread

Runs one agent turn. History is persisted per thread by the PostgresSaver
checkpointer, and a background pass extracts long-term memories.

```
POST /api/threads/{thread_id}/chat
Content-Type: application/json
X-User-Id: md_demo3
```

**Request body**

```json
{ "message": "What is 2+2? Reply with just the number." }
```

**Response** `200 OK`

```json
{
  "reply": "4",
  "thread_id": "md_demo3:c787ab7f-8d18-4238-94e1-259a42616dbe"
}
```

---

## 7. List thread messages

Returns the thread's persisted conversation.

```
GET /api/threads/{thread_id}/messages
X-User-Id: md_demo3
```

**Response** `200 OK`

```json
{
  "thread_id": "md_demo3:c787ab7f-8d18-4238-94e1-259a42616dbe",
  "messages": [
    { "role": "user", "content": "What is 2+2? Reply with just the number." },
    { "role": "assistant", "content": "4" }
  ]
}
```

---

## 8. List all memory

Returns the user's long-term memories grouped by type: `semantic`,
`episodic`, `profile`, `procedural`. Each entry is a stored memory object.
Entries written by the agent's background extraction have the shape
`{ "kind": "<Schema>", "content": { ... } }`.

```
GET /api/memory/
X-User-Id: md_demo3
```

**Response** `200 OK`

```json
{
  "semantic": [
    {
      "kind": "SemanticFact",
      "content": { "fact": "User named Dana loves hiking.", "context": "", "category": "User Profile" }
    }
  ],
  "episodic": [
    {
      "kind": "Episode",
      "content": {
        "observation": "User introduced themselves as Dana and shared they love hiking.",
        "thoughts": "Captured the user's identity and hobby for future reference.",
        "action": "Responded with \"OK\".",
        "result": "The interaction was acknowledged and recorded."
      }
    }
  ],
  "profile": [
    {
      "kind": "UserProfile",
      "content": {
        "name": "Dana",
        "age": null,
        "language": null,
        "timezone": null,
        "gender": null,
        "occupation": null,
        "communication_style": null,
        "interests": null,
        "goals": null,
        "expertise_area": null,
        "preferences": "hiking",
        "notes": null
      }
    }
  ],
  "procedural": [
    {
      "kind": "ProceduralBehaviour",
      "content": { "rules": "Reply with the exact minimal response when the user requests brevity (e.g. \"Reply with just OK\")." }
    }
  ]
}
```

---

## 9. List memory by type

Returns a single memory type. Valid `memory_type` values: `semantic`,
`episodic`, `profile`, `procedural`. An unknown type returns `404`.

```
GET /api/memory/{memory_type}
X-User-Id: md_demo3
```

**Example:** `GET /api/memory/semantic`

**Response** `200 OK`

```json
[
  {
    "kind": "SemanticFact",
    "content": { "fact": "User named Dana loves hiking.", "context": "", "category": "User Profile" }
  }
]
```

---

## Common error responses

| Status | When | Body |
|--------|------|------|
| `401 Unauthorized` | Missing/empty `X-User-Id` header | `{ "detail": "Missing X-User-Id header." }` |
| `404 Not Found` | Thread doesn't exist or isn't owned by the user | `{ "detail": "Thread not found for user." }` |
| `404 Not Found` | Unknown memory type | `{ "detail": "Unknown memory type 'bogus'." }` |
| `422 Unprocessable Entity` | Blank title on create/rename | `{ "detail": [ ... "Title cannot be empty." ... ] }` |
