# Social Media Agent Backend

Backend for asynchronous agent runs.

## Stack

- Django + Django REST Framework
- Postgres for application data and LangGraph checkpoints
- Redis as Celery broker/result backend
- Celery workers for background execution
- LangGraph for conversation state and run execution

## Core Idea

The API does not execute agent runs inline.

It accepts a request, stores a run record, enqueues work, and returns immediately. A Celery worker processes the run in the background, persists checkpointed graph state, and updates run status for polling.

## Main Concepts

- `Conversation`: a user-owned thread with a stable `thread_id`
- `AgentRun`: one execution attempt against a conversation
- LangGraph checkpoint state: durable conversation history in Postgres

## API

- `POST /api/agent/runs/`
- `GET /api/agent/runs/{id}/`
- `GET /api/agent/conversations/`
- `GET /api/agent/conversations/{id}/`
- `PATCH /api/agent/conversations/{id}/`
- `DELETE /api/agent/conversations/{id}/`

Short API details are in [docs/api.md](/Users/peymankhodabandehlouei/Documents/GitHub/socialmedia-agent-backend/docs/api.md).

## Local Run

1. Configure `.env`
2. Run migrations
3. Start Django
4. Start Celery worker

```bash
python manage.py migrate
python manage.py runserver
celery -A config worker -l info
```

## Architecture

Architecture notes are in [docs/architecture/overview.md](/Users/peymankhodabandehlouei/Documents/GitHub/socialmedia-agent-backend/docs/architecture/overview.md).
