# Duplex roadmap

The plan, progress and decisions for Duplex. Keep it up to date as stages are finished, so any new chat can pick up from here.

## Status

| Stage | Topic | Status |
|---|---|---|
| 1 | Foundation: container, Postgres, config, migrations, tests | ✅ Done |
| 2 | Package layout refactor (done), then auth and users | 🚧 In progress |
| 3 | Channels, DMs and message history over REST | Planned |
| 4 | Live messaging: WebSocket gateway and event bus | Planned |
| 5 | Tic-tac-toe inside channels | Planned |
| 6 | Presence and scaling: Redis, multiple workers | Planned |
| 7 | Load testing and hardening | Planned |

**Next step:** stage 2b, register, log in and log out. Start by deciding on the proposed auth approach below (server-side sessions or JWTs).

## Decisions

### Product
- **Games are turn-based** and live **inside channels**. Channel members can watch; only players can move.
- **Direct messages exist**, modelled as a channel with `kind = 'dm'` and exactly two members, unique per pair.
- **Usernames are case-sensitive.** `Alice` and `alice` are different users. Login matches the exact string.

### Technical
- **Modular monolith:** one app, modules talk through services, never through each other's tables.
- **Async all the way:** SQLAlchemy async with asyncpg. No blocking calls inside `async def`; slow CPU work, such as password hashing, goes through `asyncio.to_thread`.
- **User IDs are UUIDs generated in Python** (`uuid.uuid4`), so an object's ID exists before commit. `uuid.uuid7()` (Python 3.14) is an option if index performance becomes a problem.
- **Timestamps are set by the database** (`server_default=now()`, `timestamptz`).
- **One `migrations/` folder** with a single history for all modules, since they share a database and foreign keys cross modules.
- **Constraint naming convention** on `Base.metadata`, so every constraint has a predictable name (`pk_users`, `uq_users_username`).
- **One `Base`** for all models, so foreign keys work across modules and Alembic sees every table.
- **Sessions:** one per request through `SessionDep`, with `expire_on_commit=False`.
- **Migrations:** never edit a migration that has left your machine. Write a new one instead.

### Proposed, not yet decided
- **Auth:** server-side sessions in an HttpOnly cookie, rather than JWTs. They're easy to revoke and are sent with the WebSocket handshake. Requires checking `Origin`.
- **First game:** tic-tac-toe. A pure engine, `(state, move) → new state`, behind an interface that later games reuse.
- **Display names:** a free-form display name separate from the unique username, to deal with lookalike names.

## Stages

### Stage 1: Foundation ✅
Container, Compose with Postgres, settings, async sessions, the `User` model, Alembic and database tests.
- **Done when:** a test writes a real row and reads it back. ✅
- **Learned:**
  - `0.0.0.0` vs `127.0.0.1` in containers, and how port mapping works (`host:container`)
  - Compose service names are hostnames inside the network only
  - volumes, healthchecks and `depends_on: service_healthy`
  - pydantic-settings; environment variables override `.env`
  - engine and pool vs session; dependencies with `yield`; who drives a generator
  - catching specific exceptions by looking at the MRO; `OSError` vs `SQLAlchemyError`
  - `logging.getLogger(__name__)` and `logger.exception`
  - `Mapped[python_type]` vs the SQL type in `mapped_column`
  - autogenerate, naming conventions, `downgrade`
  - pytest fixtures, one event loop per test, the identity map and `expunge_all()`
  - `add()` is sync, while `flush()` and `execute()` are awaited; `pytest.raises(IntegrityError)`

### Stage 2: Package layout and auth 🚧
**2a. Refactor into packages** ✅, which also removed the `pythonpath` workaround in pytest. The target layout, with packages added as they get code:
```
src/duplex/
  main.py          app setup only
  core/            config, db, security, Base
  events/          bus interface and implementations
  realtime/        WebSocket gateway
  auth/  users/  channels/  messaging/  presence/
  games/
    service.py     sessions, players, persistence
    engine/        pure rules
```
Each module has its own router, service, models and schemas.
- **Learned:**
  - `[build-system]`, editable installs and the `src/` layout
  - models register in `Base.metadata` only when their module is imported, so `env.py` must import each one
  - one `migrations/` folder, because migrations describe the database, not a module
  - Docker layer caching: install dependencies before copying the code
  - `pip install duplex` fetches a package from PyPI; `pip install .` installs this project
  - `APIRouter` and prefixes; `basicConfig` once in the entry point, `getLogger(__name__)` per module

**2b. Register, log in, log out** with cookie sessions.
- **Learn:** password hashing (argon2 or bcrypt, run off the event loop), sessions vs JWTs, cookies (`HttpOnly`, `Secure`, `SameSite`), CSRF, `Origin` checks, Pydantic schemas for input and output.
- **Done when:** logging out really invalidates the session, and a test shows it.

### Stage 3: Channels and messages over REST
Group channels and DMs, membership, and message history.
- **Learn:** schema design, foreign keys, indexes on `(channel_id, id)`, cursor pagination instead of `OFFSET`, authorization checks.
- **Done when:** non-members are refused, and you can explain the `EXPLAIN` output of the history query.

### Stage 4: Live messaging
WebSocket gateway and an in-memory event bus behind an interface.
- **Learn:** the WebSocket handshake, auth at connect time, pub/sub, asyncio tasks and queues per connection, idempotency.
- **Design:**
  - save to Postgres first, then publish
  - every message carries a client-generated ID for deduplication
  - one envelope for all traffic: `{type, id, channel_id, payload}`
  - on reconnect, the client sends its last message ID and fetches what it missed
- **Done when:** a client that disconnects and returns has no missing or duplicate messages.

### Stage 5: Tic-tac-toe in channels
- **Data:** `games` (with `channel_id`, `state` as JSONB, `status` and `version`) and `game_moves`.
- **Each move:** load the state, run the pure engine, save it, then publish. Any worker can handle any move.
- **Learn:** state machines, pure functions, race conditions, optimistic locking (update only if `version` matches).
- **Done when:** of two simultaneous moves, exactly one succeeds.

### Stage 6: Presence and scaling
- **Learn:** Redis, keys with TTLs refreshed by heartbeats, counting connections per user (several tabs), why memory isn't shared between processes.
- **Experiment:** run `--workers 2`, watch messages go missing between workers, then switch the event bus to Redis pub/sub.
- **Done when:** users on different workers can chat.

### Stage 7: Load
- **Tools:** Locust or k6 simulating clients that connect, join channels and chat.
- **Measure:** p95 delivery latency, error rate, maximum connections.
- **Topics:**
  - slow clients: a bounded send queue per connection, disconnecting clients that fall behind
  - connection pool tuning
  - rate limits in Redis, message size limits
  - several containers behind Nginx or Traefik; killing one while clients are connected
- **Done when:** you can name the first bottleneck and show before and after numbers.
- **Out of scope on purpose:** Kafka, microservices, Kubernetes.

## Open cleanups

- Tests run against the development database. A separate test database is the usual fix once more people or CI are involved.
