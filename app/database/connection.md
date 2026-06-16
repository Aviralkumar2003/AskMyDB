# `connection.py` — The Complete Guide

> **Reading level:** Absolute beginner to intermediate developer.
> Every word of jargon is explained the first time it appears.
> Skip to any section using the Table of Contents below.

---

## Table of Contents

1. [The Big Picture — What Does This File Do?](#1-the-big-picture)
2. [Async / Await — The Foundation](#2-async--await---the-foundation)
3. [Imports — Every Line Explained](#3-imports---every-line-explained)
4. [What Is a Database Connection?](#4-what-is-a-database-connection)
5. [What Is a Connection Pool?](#5-what-is-a-connection-pool)
6. [The Logger](#6-the-logger)
7. [The Reconnect Callback — _on_reconnect_failed()](#7-the-reconnect-callback)
8. [The Pool Singleton — pool](#8-the-pool-singleton)
9. [Lifecycle Functions](#9-lifecycle-functions)
10. [The Main API — get_connection()](#10-the-main-api---get_connection)
11. [The __init__.py — Public Surface](#11-the-initpy---public-surface)
12. [How main.py Should Wire This Up](#12-how-mainpy-should-wire-this-up)
13. [End-to-End Request Walkthrough](#13-end-to-end-request-walkthrough)
14. [Error Scenarios](#14-error-scenarios)
15. [Official Documentation References](#15-official-documentation-references)

---

## 1. The Big Picture

Imagine your Python code is a chef in a restaurant kitchen, and PostgreSQL (your database on
Supabase) is the pantry in another building.

Every time the chef needs an ingredient (data), they have to:
1. **Walk to the pantry** (open a network connection)
2. **Ask for the ingredient** (run a SQL query)
3. **Walk back** (receive the result)
4. **Lock the pantry door behind them** (close the connection)

Opening that door (network handshake, TLS, auth) takes **~50–200 ms** every single time.
If every request opens and closes its own door, you spend more time walking than cooking.

A **connection pool** is a set of doors that are already open and waiting. The chef grabs a key,
uses a door, hands the key back. No walking. **~1 ms** instead of ~150 ms.

`connection.py` is the single file that:

- Creates that set of pre-opened doors (`pool`)
- Provides a safe way to grab one door (`get_connection()`)
- Opens all doors at startup (`open_pool()`)
- Closes all doors at shutdown (`close_pool()`)
- Reports how many doors are busy (`get_pool_stats()`)

**Every tool in this application imports only `get_connection()`. Nothing else.**

---

## 2. Async / Await — The Foundation

### What Is Synchronous Code?

Normal Python runs **one thing at a time**, in order:

```python
# Synchronous — blocking
result1 = fetch_from_db()   # waits 200ms before going to next line
result2 = fetch_from_db()   # waits another 200ms
# Total: 400ms
```

While waiting for the database, Python does nothing. It just sits there like a dog waiting
for a treat.

### What Is Asynchronous Code?

Async Python can **pause a task while waiting** and do something else in the meantime:

```python
# Asynchronous — non-blocking
result1, result2 = await asyncio.gather(
    fetch_from_db(),   # starts, pauses while waiting for DB
    fetch_from_db(),   # starts immediately, also pauses while waiting
)
# Total: ~200ms instead of 400ms
```

**Real-world analogy:** A waiter at a restaurant doesn't stand at table 1 waiting for their
food to cook. They take other orders. When table 1's food is ready, they come back. That's async.

### `async def` — Defining an Async Function

```python
async def open_pool() -> None:
    ...
```

The `async` keyword means this function is a **coroutine** — it can pause and resume.
You MUST call it with `await`:

```python
open_pool()        # WRONG — creates a coroutine object, does nothing
await open_pool()  # CORRECT — actually executes the function
```

### `await` — Pause and Wait

```python
await pool.open(wait=True, timeout=20.0)
```

"Run this async operation. While it's doing network I/O, let other tasks run. When done,
come back here and continue."

You can only use `await` inside an `async def` function.

### The Event Loop

The **asyncio event loop** is the engine that manages all the pausing and resuming.
Think of it as the restaurant manager who decides which waiter does what, and when.

FastMCP runs its own event loop. When you call `mcp.run(...)`, it starts the loop.

```
Your coroutines:    list_schemas()      execute_sql()       get_table_details()
                        |                   |                     |
Event Loop:    ─────────┼───────────────────┼─────────────────────┼──────
               runs one   pauses it (DB     resumes it     pauses for DB
               at a time  I/O in progress)  when DB done   I/O, etc.
```

📖 Official docs: https://docs.python.org/3/library/asyncio.html
📖 Coroutines & tasks: https://docs.python.org/3/library/asyncio-task.html

---

## 3. Imports — Every Line Explained

```python
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator
import psycopg
from psycopg_pool import AsyncConnectionPool
from app.utils.config import settings
```

### `import logging`

Python's built-in logging system. Like `print()` but professional:
- Levels: `DEBUG < INFO < WARNING < ERROR < CRITICAL`
- Messages include timestamps, module names, severity
- Can be redirected to files, cloud services, etc.
- Zero performance cost when disabled

```python
print("Opening pool...")              # amateur — hard to disable in production
logger.info("Opening pool...")        # professional — controlled by log config
logger.critical("Database down!")     # always shows, triggers alerts
```

📖 Official docs: https://docs.python.org/3/library/logging.html
📖 Logging HOWTO: https://docs.python.org/3/howto/logging.html

---

### `from contextlib import asynccontextmanager`

A **context manager** is anything you use with `with`:

```python
with open("file.txt") as f:     # open() is a context manager
    data = f.read()
# file automatically closed here — even if an error occurred
```

`asynccontextmanager` is the async version. You decorate a generator function with it
to create an `async with` resource manager. The decorator converts the generator into an
object that supports the `async with` protocol.

📖 Official docs: https://docs.python.org/3/library/contextlib.html#contextlib.asynccontextmanager

---

### `from typing import AsyncGenerator`

`typing` provides **type hints** — labels that tell readers (and IDEs) what type a variable
or return value is.

```python
AsyncGenerator[psycopg.AsyncConnection, None]
```

This says: "An async generator that yields `AsyncConnection` objects, returns None when done."

Python doesn't enforce type hints at runtime — they're for IDEs, linters, and human readers.

📖 Official docs: https://docs.python.org/3/library/typing.html#typing.AsyncGenerator

---

### `import psycopg`

**psycopg** (version 3) is the Python driver for PostgreSQL.
It's the translator between Python and your Postgres database.

```
Your Python code  <->  psycopg  <->  PostgreSQL (Supabase)
```

Why psycopg3 instead of psycopg2?

| Feature             | psycopg2          | psycopg3               |
|---------------------|-------------------|------------------------|
| Async support       | No (threads only) | Native async/await     |
| Named server cursors| Complex           | Simple cursor(name=)   |
| Actively maintained | Bug-fixes only    | Active development     |

📖 Official docs: https://www.psycopg.org/psycopg3/docs/
📖 Async operations: https://www.psycopg.org/psycopg3/docs/advanced/async.html
📖 Differences from psycopg2: https://www.psycopg.org/psycopg3/docs/basic/from_pg2.html

---

### `from psycopg_pool import AsyncConnectionPool`

`psycopg_pool` is a **separate package** from psycopg (installed via `psycopg[pool]` extra).

Four pool classes exist:

| Class                    | Sync/Async | Pre-warms? | Best for               |
|--------------------------|-----------|-----------|-------------------------|
| ConnectionPool           | Sync      | Yes       | Multi-threaded apps     |
| AsyncConnectionPool      | Async     | Yes       | **This app** — FastMCP  |
| NullConnectionPool       | Sync      | No        | Behind PgBouncer, CLIs  |
| AsyncNullConnectionPool  | Async     | No        | Serverless, per-request |

We use `AsyncConnectionPool` because our app is async and we want pre-warmed connections.

📖 Official docs: https://www.psycopg.org/psycopg3/docs/api/pool.html
📖 Pool guide: https://www.psycopg.org/psycopg3/docs/advanced/pool.html

---

### `from app.utils.config import settings`

`settings` is the Pydantic `Settings` object from `app/utils/config.py`.
It reads `POSTGRES_URL` from your `.env` file and exposes it as `settings.db_url`.

```python
# app/utils/config.py
class Settings(BaseSettings):
    db_url: str = Field(alias="POSTGRES_URL")
settings = Settings()   # reads .env at import time
```

Using `settings` instead of `os.environ["POSTGRES_URL"]` gives you:
- **Validation** — Pydantic raises error at startup if variable is missing
- **Type safety** — always a `str`, never None
- **Testability** — easy to override in tests

📖 pydantic-settings: https://docs.pydantic.dev/latest/concepts/pydantic_settings/
📖 python-dotenv: https://pypi.org/project/python-dotenv/

---

## 4. What Is a Database Connection?

A **database connection** is a persistent two-way communication channel between
your Python process and the Postgres server.

Think of it as a **phone call** to the database:

```
Python                              PostgreSQL (Supabase)
  |── "Hello, I'm Aviral" ─────────►|  (TCP handshake)
  |◄─ "Hello, authenticated" ────────|  (auth)
  |── "SELECT * FROM orders" ───────►|  (query)
  |◄─ [(1,"Alice"),(2,"Bob")] ───────|  (results)
  |── "Goodbye" ──────────────────── ►|
  |◄─ "Goodbye" ──────────────────── |  (connection closed)
```

Opening this "call" involves:
1. TCP socket creation (~1 ms)
2. TLS handshake for encryption (~50–100 ms to Supabase)
3. Postgres authentication (~20–50 ms)
4. Session setup (~5–10 ms)

**Total: ~75–160 ms just to say hello.** Before any real work happens.

---

## 5. What Is a Connection Pool?

A connection pool pre-creates connections and keeps them alive. When your code
needs one, it borrows it; when done, it returns it.

```
Without pool:                     With pool (min_size=2):
──────────────                    ───────────────────────
Tool call arrives                 Tool call arrives
  |─ Open TCP (~1ms)                |─ Grab conn from pool (~0.1ms)
  |─ TLS (~80ms)                    |─ Run query (~5ms)
  |─ Auth (~30ms)                   └─ Return conn to pool (~0.1ms)
  |─ Run query (~5ms)
  └─ Close (~5ms)                 Total: ~5.2ms
Total: ~121ms
```

The pool maintains connections in the background. Even when no queries run,
the connections stay alive — the "phone line stays open."

---

## 6. The Logger

```python
logger = logging.getLogger(__name__)
```

- `logging.getLogger()` returns a Logger for the given name.
- `__name__` is a special Python variable equal to the module's dotted path: `"app.database.connection"`

All log messages from this module are labeled `app.database.connection`:

```
INFO     app.database.connection  Opening DB connection pool...
INFO     app.database.connection  DB pool ready - pool_min=2 pool_max=10 pool_size=2
CRITICAL app.database.connection  [askmydb-pool] Could not reconnect...
```

Using `__name__` instead of a hardcoded string means if you rename the file,
the log label updates automatically.

---

## 7. The Reconnect Callback

```python
def _on_reconnect_failed(p: AsyncConnectionPool) -> None:
    logger.critical(
        "[%s] Could not reconnect to the database after repeated attempts."
        "Check DATABASE_URL and Supabase project status.",
        p.name,
    )
```

### What Does "Reconnect" Mean?

The pool monitors its connections. If one breaks, it tries to create a new one
with **exponential backoff**:

```
Attempt 1: wait 1s  → retry
Attempt 2: wait 2s  → retry
Attempt 3: wait 4s  → retry
Attempt 4: wait 8s  → retry
...
After reconnect_timeout=60s total: give up → call this function
```

### Why the Underscore Prefix `_on_reconnect_failed`?

A leading underscore means **"internal/private"** — don't import or use this
outside this module. Python doesn't enforce it, but it's a universal convention.

### Function Signature

```python
def _on_reconnect_failed(p: AsyncConnectionPool) -> None:
```

| Part                    | Meaning                                              |
|-------------------------|------------------------------------------------------|
| `def` (not async!)      | Regular synchronous function                         |
| `_on_reconnect_failed`  | Private (underscore prefix)                          |
| `p: AsyncConnectionPool`| Parameter typed as the pool object                  |
| `-> None`               | Returns nothing                                      |

**Why sync (`def`) and not async (`async def`)?**
The pool calls this from its internal background worker. psycopg_pool requires
this callback to be a regular sync function. If async, the pool would get a
coroutine object back and never execute it.

### `%s` in Log Messages

```python
logger.critical("[%s] Could not reconnect...", p.name)
```

`%s` is a placeholder. `p.name` is `"askmydb-pool"`.

Preferred over f-strings in logging because:
- String interpolation is **skipped entirely** if log level is not active
- Avoids unnecessary string concatenation in production

---

## 8. The Pool Singleton

```python
pool: AsyncConnectionPool = AsyncConnectionPool(
    conninfo=settings.db_url,
    open=False,
    min_size=2,
    max_size=10,
    timeout=30.0,
    max_waiting=20,
    max_lifetime=1800.0,
    max_idle=300.0,
    reconnect_timeout=60.0,
    reconnect_failed=_on_reconnect_failed,
    check=AsyncConnectionPool.check_connection,
    kwargs={"prepare_threshold": None},
    name="askmydb-pool",
)
```

### What Is a "Singleton"?

An object created **exactly once** for the lifetime of the application, shared everywhere.

```python
# This runs ONCE when Python first imports this module
pool = AsyncConnectionPool(...)

# Every module that does `from app.database import pool` gets the SAME object
# Not a copy — the EXACT SAME pool instance
```

Python's import system caches modules. The first import runs the module code.
Every subsequent import returns the cached version.

---

### Every Parameter Dissected

#### `conninfo=settings.db_url`

**Type:** `str` or `Callable[[], str]`

The full PostgreSQL connection URI:
```
postgresql://postgres:mypassword@db.abc123.supabase.co:5432/postgres
     ^         ^          ^              ^                   ^       ^
  protocol  username   password         host                port  database
```

**Why callable?** In advanced setups you might rotate secrets. If conninfo is a function,
the pool calls it each time it creates a new connection — always fresh credentials.

---

#### `open=False`

**Type:** `bool`  **Default:** `True` (but deprecated for async!)

Whether to open (start connecting) immediately when the object is created.

```python
pool = AsyncConnectionPool(open=False, ...)
# Pool object exists in memory. Zero connections. Zero network activity.

await pool.open(wait=True)   # NOW connections are made (event loop is running)
```

If `open=True` in async context, you'd run async code during synchronous import
time — before the asyncio event loop exists. This is deprecated and will be an
error in future versions.

> **Rule:** Always `open=False` for AsyncConnectionPool. Always `await pool.open()` later.

📖 psycopg3 warning: https://www.psycopg.org/psycopg3/docs/advanced/pool.html#other-ways-to-create-a-pool

---

#### `min_size=2`

**Type:** `int`  **Default:** `4`

The minimum connections the pool keeps alive at all times.

**Analogy:** Like a call centre where 2 agents are always on standby, even at 3am.
The moment a call comes in, it's answered instantly.

**Why 2 here?** AskMyDB handles sequential Claude tool calls. Rarely more than
1-2 simultaneous DB requests. Supabase free tier has ~60 connection limit — 2 idle is respectful.

---

#### `max_size=10`

**Type:** `int | None`  **Default:** `None` (= same as min_size, fixed pool)

Maximum total connections including active and idle.

If `max_size > min_size`, the pool is **dynamic** — grows during spikes, shrinks during quiet periods.

```
min_size=2, max_size=10:
  Quiet time: [conn1, conn2]                     (2 connections)
  Rush hour:  [conn1, conn2, conn3...conn10]     (up to 10)
  After rush: [conn1, conn2]                     (idle ones closed by max_idle)
```

---

#### `timeout=30.0`

**Type:** `float` (seconds)  **Default:** `30.0`

How long a caller will wait to receive a connection before giving up.

```
All 10 connections busy → caller joins queue → waits → after 30s → PoolTimeout raised
```

**Analogy:** You walk into a call centre, all agents are busy. "We'll get to you within
30 seconds." After 30 seconds — you leave (error raised).

---

#### `max_waiting=20`

**Type:** `int`  **Default:** `0` (unlimited queue)

Maximum callers that can queue waiting for a connection.

If 20 requests are queued and a 21st arrives → `TooManyRequests` raised immediately.

**Why cap it?** During a DB outage, an unlimited queue could accumulate thousands of waiting
requests, consuming memory and worsening recovery. A cap ensures fast, clear failure.

---

#### `max_lifetime=1800.0`

**Type:** `float` (seconds)  **Default:** `3600.0` (1 hour)

How long a single connection can live before being recycled.

**Why 30 minutes?** Cloud firewalls (AWS, Supabase) kill TCP connections idle for >10 minutes.
By proactively cycling connections every 30 min, we never hand a silently dead connection to a caller.

**The ±5% jitter:** psycopg_pool reduces `max_lifetime` by a random 0-5% per connection,
so all connections don't expire simultaneously:
```
conn1 max_lifetime: 1800 x 0.97 = 1746s
conn2 max_lifetime: 1800 x 0.99 = 1782s
```

---

#### `max_idle=300.0`

**Type:** `float` (seconds)  **Default:** `600.0` (10 minutes)

How long extra connections (beyond min_size) can sit unused before being closed.

```
Rush created 8 connections.
After 300s idle: close them.
Pool shrinks 8 → 2 (min_size connections are never closed by max_idle).
```

---

#### `reconnect_timeout=60.0`

**Type:** `float` (seconds)  **Default:** `300.0` (5 minutes)

Total time the pool will retry reconnecting before calling `reconnect_failed`.

We set 60s instead of 300s because Supabase issues are either:
- Immediately fixable (wrong URL) → fail fast, developer sees error quickly
- Not fixable by waiting (paused project) → log CRITICAL, developer acts

---

#### `reconnect_failed=_on_reconnect_failed`

**Type:** `Callable[[AsyncConnectionPool], None]`  **Default:** `None`

Callback called when `reconnect_timeout` is reached.

**Why not `None`?** With `None`, the pool silently retries forever with no output.
Our callback logs `CRITICAL`, making the problem immediately visible.

---

#### `check=AsyncConnectionPool.check_connection`

**Type:** `Callable[[AsyncConnection], Awaitable[None]]`  **Default:** `None`

Callback called every time a connection is handed to a caller, to verify it's alive.

`AsyncConnectionPool.check_connection` is a built-in static method that runs:
```sql
SELECT 1
```
If it fails, pool discards that connection and gives a fresh one instead.

**Trade-off:** One extra network round-trip per acquisition (~1-2 ms). For AskMyDB's
use case, this cost is negligible and worth the guarantee.

---

#### `kwargs={"prepare_threshold": None}`

**Type:** `dict[str, Any]`  **Default:** `None`

Extra keyword arguments passed to `psycopg.AsyncConnection.connect()` for every new connection.

##### `prepare_threshold=None`

psycopg3 has a client-side **prepared statement cache**.

```
Normal (prepare_threshold > 0):
  Query #1: "SELECT * FROM orders WHERE id=1" → PREPARE stmt1 → EXECUTE stmt1(1)
  Query #2: "SELECT * FROM orders WHERE id=2" → EXECUTE stmt1(2)  <- faster!
```

**The Supabase problem:** Supabase uses PgBouncer in **transaction mode** on port 6543.
PgBouncer routes each transaction to potentially a different Postgres backend.
Prepared statements are stored per backend, not per PgBouncer session:

```
Request 1: PgBouncer → backend A → PREPARE stmt1 (stored in A)
Request 2: PgBouncer → backend B → EXECUTE stmt1 → ERROR: "stmt1 does not exist"
```

Setting `prepare_threshold=None` disables the prepared statement cache entirely.
Each query is parsed fresh. Slightly slower per query, but no errors.

> Note: If you switch from port 6543 (transaction pooler) to port 5432 (session pooler
> or direct connection), you can remove this and enjoy prepared statement speedups.

📖 psycopg3 prepared statements: https://www.psycopg.org/psycopg3/docs/advanced/prepare.html
📖 PgBouncer transaction pooling: https://www.pgbouncer.org/features.html

---

#### `name="askmydb-pool"`

**Type:** `str`  **Default:** Auto-generated ("pool-1", "pool-2", etc.)

Human-readable name that appears in log messages:
```
CRITICAL app.database.connection [askmydb-pool] Could not reconnect...
```

---

## 9. Lifecycle Functions

### `open_pool()` — Startup

```python
async def open_pool() -> None:
    logger.info("Opening DB connection pool...")
    await pool.open(wait=True, timeout=20.0)
    stats = pool.get_stats()
    logger.info(
        "DB pool ready - pool_min=%d pool_max=%d pool_size=%d",
        stats.get("pool_min", 0),
        stats.get("pool_max", 0),
        stats.get("pool_size", 0)
    )
```

**Signature breakdown:**

| Part        | Value         | Meaning                     |
|-------------|---------------|-----------------------------|
| `async def` | —             | Must be called with `await` |
| `open_pool` | —             | Public name (no underscore) |
| `()`        | no parameters | Takes no arguments          |
| `-> None`   | —             | Returns nothing             |

#### `await pool.open(wait=True, timeout=20.0)`

- Starts background workers and begins creating `min_size` connections.
- `wait=True`: block until all `min_size` connections are ready.
- If Postgres unreachable: raises `PoolTimeout` after 20 seconds.
- **Fail-fast at startup** is best practice. Better to crash loudly on boot
  than to silently serve requests that will fail on the first DB call.

#### `stats.get("pool_min", 0)` vs `stats["pool_min"]`

`.get(key, default)` returns `0` if the key doesn't exist, instead of raising `KeyError`.
This is defensive programming.

---

### `close_pool()` — Shutdown

```python
async def close_pool() -> None:
    logger.info("Closing DB connection pool...")
    await pool.close()
    logger.info("DB connection pool closed.")
```

**Signature:** `async def close_pool() -> None`

**What `pool.close()` does:**
1. Stops accepting new `connection()` requests
2. Waits for active connections to finish current work
3. Closes each connection gracefully
4. Stops background worker tasks

This is **graceful shutdown** — in-progress queries finish before the door closes.

---

### `get_pool_stats()` — Observability

```python
def get_pool_stats() -> dict:
    return pool.get_stats()
```

**Signature:** `def get_pool_stats() -> dict`

**Why sync (not async)?** `pool.get_stats()` just reads in-memory counters.
No network I/O. Synchronous is correct.

**Key fields in the returned dict:**

| Field               | Meaning                                    | Healthy value |
|---------------------|--------------------------------------------|---------------|
| `pool_size`         | Current open connections                   | >= 2          |
| `pool_available`    | Idle connections ready to serve            | >= 1          |
| `requests_waiting`  | Tasks waiting for a connection right now   | 0             |
| `requests_errors`   | Cumulative connection errors since opened  | Should be low |
| `pool_min`          | Configured min_size                        | 2             |
| `pool_max`          | Configured max_size                        | 10            |

---

## 10. The Main API — get_connection()

```python
@asynccontextmanager
async def get_connection(
    autocommit: bool = True,
) -> AsyncGenerator[psycopg.AsyncConnection, None]:
    async with pool.connection() as conn:
        await conn.set_autocommit(autocommit)
        yield conn
```

This is **the only function that tool modules should import and use.**

### What Is a Context Manager? (Deep Dive)

A context manager guarantees cleanup happens even when things go wrong:

```python
# Without context manager — risky
conn = await pool.getconn()
result = await conn.execute("SELECT * FROM orders")
await pool.putconn(conn)   # easy to forget! and if exception occurs above, this never runs

# With context manager — safe and clean
async with get_connection() as conn:
    result = await conn.execute("SELECT * FROM orders")
# conn is returned to pool here, even if an exception occurred inside the block
```

### What Is `yield`?

`yield` turns a function into a **generator** — a function that can produce values
one at a time and pause between them.

Inside an `@asynccontextmanager` function, `yield` is the split point:

```python
@asynccontextmanager
async def get_connection(autocommit=True):
    # SETUP: runs when `async with` is entered
    async with pool.connection() as conn:
        await conn.set_autocommit(autocommit)
        yield conn          # PAUSE HERE — hand conn to caller
    # TEARDOWN: runs when `async with` block exits
    # async with pool.connection() exits → conn returned to pool automatically
```

The caller gets `conn`. When the caller's `async with` block ends (cleanly or with
an exception), Python resumes from after `yield` and runs the teardown.

### Function Signature Fully Explained

```python
async def get_connection(
    autocommit: bool = True,
) -> AsyncGenerator[psycopg.AsyncConnection, None]:
```

| Part                                              | Meaning                                    |
|---------------------------------------------------|--------------------------------------------|
| `async def`                                       | Coroutine function; used with `async with` |
| `get_connection`                                  | Public name (no underscore)                |
| `autocommit: bool = True`                         | One optional parameter, defaults to True   |
| `-> AsyncGenerator[psycopg.AsyncConnection, None]`| Yields AsyncConnection objects             |

### The `autocommit` Parameter

#### What Is a Transaction?

A **transaction** is a group of SQL statements treated as one unit.
Either all succeed (commit) or none take effect (rollback).

```sql
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
COMMIT;  -- save both changes, or ROLLBACK to undo both
```

#### autocommit=True (default)

Each SQL statement is its own transaction, immediately committed.
Like paying for each item individually at a checkout.

Use for: `list_schemas`, `list_tables`, `get_table_details`, `get_row_count`

```python
async with get_connection() as conn:         # autocommit=True is default
    rows = await conn.execute("SELECT schema_name FROM ...")
    # Each SELECT is immediately committed — perfect for simple read-only lookups
```

#### autocommit=False

Statements are grouped in a transaction until you COMMIT or ROLLBACK.
Like filling a shopping cart and checking out all at once.

Use for: `execute_readonly_sql` (needs SET LOCAL to share a transaction with the query)

```python
async with get_connection(autocommit=False) as conn:
    async with conn.cursor(name="fetch_cursor") as cur:
        # SET LOCAL only affects the CURRENT TRANSACTION
        # With autocommit=True, each statement = separate transaction,
        # so SET LOCAL would have zero effect on the next query!
        await cur.execute("SET LOCAL statement_timeout = '5s'")
        await cur.execute(query)
        rows = await cur.fetchmany(501)
    await conn.rollback()  # read-only: always rollback, never commit
```

#### `await conn.set_autocommit(autocommit)`

`AsyncConnection.set_autocommit()` reconfigures an open connection's autocommit mode
in-place. It's async because it may need to send a message to Postgres to close any
open transaction.

**Why not two separate pools?** Simpler architecture. Same connections serve both modes.
The overhead of `set_autocommit()` is microseconds (local only).

📖 Transactions guide: https://www.psycopg.org/psycopg3/docs/basic/transactions.html
📖 AsyncConnection API: https://www.psycopg.org/psycopg3/docs/api/connections.html

### How Tool Modules Use get_connection()

```python
from app.database import get_connection

# Schema tool — autocommit=True (default)
async def list_schemas() -> dict:
    async with get_connection() as conn:
        result = await conn.execute(
            "SELECT schema_name FROM information_schema.schemata"
        )
        schemas = [row[0] async for row in result]
    return {"schemas": schemas}
    # conn is automatically returned to pool here


# SQL execution tool — autocommit=False
async def execute_readonly_sql(query: str) -> dict:
    try:
        async with get_connection(autocommit=False) as conn:
            async with conn.cursor(name="fetch_cursor") as cur:
                await cur.execute("SET LOCAL statement_timeout = '5s'")
                await cur.execute(query)
                col_names = [desc[0] for desc in cur.description]
                rows = await cur.fetchmany(501)
            await conn.rollback()  # always rollback — read-only tool

        truncated = len(rows) > 500
        rows = rows[:500]
        return {
            "columns": col_names,
            "rows": [dict(zip(col_names, r)) for r in rows],
            "row_count": len(rows),
            "truncated": truncated,
        }
    except Exception as e:
        return {"error": True, "code": "UNKNOWN", "message": str(e)}
```

---

## 11. The `__init__.py` — Public Surface

```python
# app/database/__init__.py
from app.database.connection import (
    close_pool,
    get_connection,
    get_pool_stats,
    open_pool,
    pool,
)
__all__ = ["pool", "open_pool", "close_pool", "get_connection", "get_pool_stats"]
```

### What Is `__init__.py`?

Every directory Python treats as a **package** needs `__init__.py`.
When Python imports a package, it runs this file first.

By re-exporting symbols here, tools can write:
```python
from app.database import get_connection   # clean
```
instead of:
```python
from app.database.connection import get_connection   # verbose
```

### `__all__`

Controls what `from app.database import *` exports. More importantly, it explicitly
declares the **public API** of this package.

---

## 12. How main.py Should Wire This Up

```python
# main.py
import asyncio
from app.database import open_pool, close_pool

async def main():
    await open_pool()        # 1. Connect to Postgres, warm the pool
    try:
        mcp.run(             # 2. Start serving Claude tool calls
            transport="streamable-http",
            port=8000,
        )
    finally:
        await close_pool()   # 3. Gracefully close all connections on exit
        # `finally` runs even if mcp.run() crashes

asyncio.run(main())
```

---

## 13. End-to-End Request Walkthrough

Claude calls `list_schemas`. Here's what happens at the connection level:

```
1. Claude HTTP POST → FastMCP → list_schemas() tool handler called

2. Tool handler: `async with get_connection() as conn:`
   └─ asynccontextmanager enters
   └─ pool.connection() called
      └─ Pool checks: any of 2 warm connections available?
      └─ Yes → takes conn1 out of idle pool (<1ms)
      └─ check_connection fires: sends "SELECT 1" to Postgres (~2ms)
      └─ Connection is healthy ✓
   └─ conn.set_autocommit(True) → configure autocommit (~0ms, local)
   └─ yield conn → tool handler gets the connection

3. Tool runs: await conn.execute("SELECT schema_name FROM ...")
   └─ psycopg sends SQL over open connection (~5ms round trip)
   └─ Postgres returns rows

4. Tool processes rows, prepares result dict

5. async with get_connection() block exits
   └─ pool.connection() context exits
      └─ conn1 returned to idle pool
      └─ pool now has 2 idle connections again

6. FastMCP serializes result dict → HTTP 200 → Claude
```

**Total: ~7ms** (2ms health check + 5ms query)
**vs fresh connection each time: ~160ms** (TLS + auth + query + close)

---

## 14. Error Scenarios

### A: Database is down at startup

```
await pool.open(wait=True, timeout=20.0)
  → tries to create 2 connections
  → Postgres unreachable
  → retries with backoff for 20 seconds
  → raises PoolTimeout

main.py crashes: "PoolTimeout: couldn't get a connection within timeout"
```

Effect: App doesn't start. Developer sees clear error, fixes DATABASE_URL.

---

### B: Connection dies mid-operation

```
pool.connection() gives conn1
  → check_connection detects conn1 is broken
  → pool discards conn1, creates conn2 in background
  → caller gets conn2 (within timeout)
  → tool runs normally
```

Handled automatically by `check=AsyncConnectionPool.check_connection`.

---

### C: All connections are busy

```
10 simultaneous tool calls → all 10 connections busy

Tool call 11 → joins waiting queue → waits up to 30s → gets a connection when one frees up

Tool call 21 (while 20 already queued):
  → max_waiting=20 reached
  → TooManyRequests raised immediately (no waiting for timeout)
```

---

### D: Supabase free-tier project paused

```
_on_reconnect_failed called after 60s:
  CRITICAL [askmydb-pool] Could not reconnect to the database after repeated attempts...

Pool keeps retrying in background.
Developer sees CRITICAL log → opens supabase.com → resumes project.
Pool reconnects automatically when Supabase comes back.
```

---

## 15. Official Documentation References

### Python Standard Library

| Topic                      | URL                                                                              |
|----------------------------|----------------------------------------------------------------------------------|
| asyncio event loop         | https://docs.python.org/3/library/asyncio.html                                   |
| asyncio coroutines & tasks | https://docs.python.org/3/library/asyncio-task.html                              |
| asynccontextmanager        | https://docs.python.org/3/library/contextlib.html#contextlib.asynccontextmanager |
| AsyncGenerator type hint   | https://docs.python.org/3/library/typing.html#typing.AsyncGenerator              |
| logging HOWTO              | https://docs.python.org/3/howto/logging.html                                     |
| logging API reference      | https://docs.python.org/3/library/logging.html                                   |

### psycopg3 (psycopg)

| Topic                       | URL                                                                         |
|-----------------------------|-----------------------------------------------------------------------------|
| Installation                | https://www.psycopg.org/psycopg3/docs/basic/install.html                   |
| Basic usage                 | https://www.psycopg.org/psycopg3/docs/basic/usage.html                     |
| Async operations            | https://www.psycopg.org/psycopg3/docs/advanced/async.html                  |
| Connection pools guide      | https://www.psycopg.org/psycopg3/docs/advanced/pool.html                   |
| psycopg_pool API reference  | https://www.psycopg.org/psycopg3/docs/api/pool.html                        |
| AsyncConnection API         | https://www.psycopg.org/psycopg3/docs/api/connections.html                 |
| Transactions                | https://www.psycopg.org/psycopg3/docs/basic/transactions.html              |
| Cursor types (server-side)  | https://www.psycopg.org/psycopg3/docs/advanced/cursors.html                |
| Prepared statements         | https://www.psycopg.org/psycopg3/docs/advanced/prepare.html                |
| Differences from psycopg2   | https://www.psycopg.org/psycopg3/docs/basic/from_pg2.html                  |

### Configuration

| Topic                       | URL                                                           |
|-----------------------------|---------------------------------------------------------------|
| pydantic-settings           | https://docs.pydantic.dev/latest/concepts/pydantic_settings/ |
| python-dotenv               | https://pypi.org/project/python-dotenv/                      |

### Pool Theory (Language-Agnostic, Must-Read)

| Topic                          | URL                                                                       |
|--------------------------------|---------------------------------------------------------------------------|
| HikariCP pool sizing analysis  | https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing        |
| PgBouncer transaction pooling  | https://www.pgbouncer.org/features.html                                   |

---

*This document lives alongside `connection.py` as its canonical explanation.*
*Keep it updated whenever `connection.py` changes.*
