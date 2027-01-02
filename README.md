# Duplex

An online communication app: group channels, direct messages, presence, and turn-based games played inside channels.

It is a learning project, built step by step to understand async Python, real-time systems and how to handle load. See [ROADMAP.md](ROADMAP.md) for the plan, progress and design decisions.

## Stack

- **Python 3.13** with [uv](https://docs.astral.sh/uv/) for dependencies
- **FastAPI** for the HTTP API, and later the WebSocket gateway
- **PostgreSQL 18** through SQLAlchemy 2 (async) and asyncpg
- **Alembic** for database migrations
- **Redis** for presence and pub/sub (planned)
- **Docker Compose** for local development
- **pytest** with pytest-asyncio, and **ruff** for linting and formatting

## Architecture

A modular monolith: one Python application, split into modules that talk to each other through their services, not each other's tables.

```mermaid
flowchart TD
    Client[Web Client] --> API[FastAPI]
    Client --> WS[WebSocket Gateway]

    subgraph Python["Python Application"]
        API --> Auth[Authentication]
        API --> Users[Users]
        API --> Channels[Channels]

        WS --> Messaging[Messaging]
        WS --> Presence[Presence]
        WS --> Games[Game Management]

        Games --> Engine[Python Game Engine]

        Messaging --> Events[Internal Event Bus]
        Channels --> Events
        Games --> Events
        Events --> WS
    end

    Auth --> DB[(PostgreSQL)]
    Users --> DB
    Channels --> DB
    Messaging --> DB
    Games --> DB

    Presence --> Redis[(Redis)]
```

## Project layout

The application is an installable package in `src/duplex/`. `uv sync` installs it in editable mode, so `import duplex` works from anywhere in the virtual environment.

```
src/duplex/
  main.py             app setup: logging and routers
  core/
    config.py         settings, read from the environment and .env
    db.py             engine, session factory, SessionDep
    health.py         health check endpoints
    models.py         SQLAlchemy Base (with naming convention)
  users/
    models.py         User model
migrations/           Alembic environment and versions, shared by all modules
tests/                pytest tests (run against the dev database, rolled back)
exercises/            standalone learning exercises
Dockerfile            API image
docker-compose.yml    db (Postgres) and api services
```

Each new module with models must be imported in `migrations/env.py`. Otherwise autogenerate doesn't see its tables and writes a migration that drops them.

The image contains a copy of the code, so run `docker compose up --build -d` after changing it.

## Getting started

Requirements: Docker with Compose, uv and Python 3.13.

1. **Create `.env`** from the example:
   ```
   cp .env.example .env
   ```
   Set `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB`, and add a `DATABASE_URL` for tools running on your machine (Alembic, pytest):
   ```
   DATABASE_URL=postgresql+asyncpg://<user>:<password>@localhost:5432/<db>
   ```
   Use `localhost` here. The `api` container gets its own `DATABASE_URL` from `docker-compose.yml`, with `db` as the host.

2. **Install dependencies** locally:
   ```
   uv sync
   ```

3. **Start the stack:**
   ```
   docker compose up --build -d
   docker compose ps          # db should be "healthy"
   ```

4. **Apply migrations:**
   ```
   uv run alembic upgrade head
   ```

5. **Check it works:**
   ```
   curl localhost:8000/health/ping   # {"message":"pong!"}
   curl localhost:8000/health/db     # {"status":"healthy"}
   ```
   Interactive API docs are at http://localhost:8000/docs.

## Everyday commands

| Task | Command |
|---|---|
| Start or rebuild | `docker compose up --build -d` |
| Stop (keeps data) | `docker compose down` |
| Stop and **delete the database** | `docker compose down -v` |
| API logs | `docker compose logs -f api` |
| Open psql | `docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'` |
| Run tests | `uv run pytest -v` |
| Lint and format | `uv run ruff check --fix . && uv run ruff format .` |
| New migration | `uv run alembic revision --autogenerate -m "describe change"` |
| Apply migrations | `uv run alembic upgrade head` |
| Undo last migration | `uv run alembic downgrade -1` |
| Current migration | `uv run alembic current` |

**Always read a generated migration before applying it.** Autogenerate can miss renames and other changes. An empty autogenerate means the models and the database agree.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health/ping` | Liveness check |
| GET | `/health/db` | Database check: 200 if reachable, 503 if not |

## Troubleshooting

- **`Temporary failure in name resolution`:** the hostname can't be found. On your machine, `DATABASE_URL` must use `localhost`, not `db`. Inside containers it's the other way round. You also get this from the API when the `db` container is stopped.
- **Connection refused on `localhost:5432`:** check that `docker compose ps` shows `127.0.0.1:5432->5432/tcp` for `db`. If it doesn't, recreate it with `docker compose up -d --force-recreate db`. Data is kept in the `db_data` volume.
- **API unreachable from the host:** the app must listen on `0.0.0.0` inside the container, and the right side of `-p` / `ports:` must match the app's port.
- **Changed `POSTGRES_*` values have no effect:** Postgres reads them only when the volume is empty. Change them with SQL, or reset the database with `docker compose down -v`, which deletes all data.
- **`attached to a different loop` in tests:** an engine or pooled connection was shared between tests. Each test has its own event loop, so create the engine inside the fixture.
