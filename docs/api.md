# API

## Auth

- `POST /api/auth/sign-up/`:
  Gets `email`, `password`.

- `POST /api/auth/sign-in/`:
  Gets `email`, `password`.

- `POST /api/auth/refresh/`:
  Gets `refresh`.

## Agent

- `POST /api/agent/runs/`:
  Gets `message`, optional `conversation_id`.

- `GET /api/agent/runs/{id}/`:
  Gets no body.

- `GET /api/agent/conversations/`:
  Gets no body.

- `GET /api/agent/conversations/{id}/`:
  Gets no body.

- `PATCH /api/agent/conversations/{id}/`:
  Gets `title`.

- `DELETE /api/agent/conversations/{id}/`:
  Gets no body.

- `GET /health/`:
  Gets no body.
