# Architecture Overview

## Style

This backend uses an asynchronous job-queue architecture:

- Django handles request validation and persistence
- Redis buffers work between API and workers
- Celery workers execute long-running agent runs
- Postgres stores application state and LangGraph checkpoints

## Request Flow

1. Client calls `POST /api/agent/runs/`
2. API validates input
3. API creates `Conversation` if needed
4. API creates `AgentRun` with status `queued`
5. API enqueues Celery task
6. API returns `202 Accepted`
7. Worker picks task and marks run `running`
8. Worker invokes LangGraph using the conversation `thread_id`
9. Worker stores final result and marks run `completed` or `failed`
10. Client polls `GET /api/agent/runs/{id}/`

## Concurrency Rules

- Max `1` active run per conversation
- Max `5` active runs per user
- Same-conversation conflict returns `409`
- Per-user limit returns `429`

## Why This Shape

- API stays fast even for long agent runs
- execution is durable and observable
- run status is easy to poll
- worker capacity can be scaled independently
