import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import psycopg
from psycopg_pool import AsyncConnectionPool

from app.utils.config import settings

logger=logging.getLogger(__name__)

def _on_reconnect_failed(p:AsyncConnectionPool)->None:
    logger.critical(
        "[%s] Could not reconnect to the database after repeated attempts." \
        "Check DATABASE_URL and Supabase project status.",
        p.name,
    )

pool:AsyncConnectionPool=AsyncConnectionPool(
conninfo=settings.db_url,
    open=False,                      # Do NOT open at import time (async-unsafe)
    min_size=2,                      # Keep 2 connections warm at all times
    max_size=10,                     # Hard cap — Supabase free tier allows ~60
    timeout=30.0,                    # Max seconds a caller will wait for a conn
    max_waiting=20,                  # Reject new requests if 20+ are queued
    max_lifetime=1800.0,             # Recycle connections every 30 min
    max_idle=300.0,                  # Close extra idle connections after 5 min
    reconnect_timeout=60.0,          # Give up re-connecting after 60 s
    reconnect_failed=_on_reconnect_failed,   # Alert, never swallow silently
    check=AsyncConnectionPool.check_connection,  # Validate conn before use
    kwargs={
        # Disable client-side prepared-statement cache.
        # Required when connecting via Supabase/PgBouncer transaction pooler
        # (port 6543), which does not persist prepared statements across
        # transactions and will raise "prepared statement already exists".
        "prepare_threshold": None,
    },
    name="askmydb-pool", 
)

async def open_pool()->None:
    logger.info("Opening DB connection pool...")
    await pool.open(wait=True, timeout=20.0)
    # `wait=True` blocks until min_size connections are ready.
    # A PoolTimeout here means the DATABASE_URL is wrong or Supabase is paused.
    stats=pool.get_stats()
    logger.info(
        "DB pool ready - pool_min=%d pool_max=%d pool_size=%d",
        stats.get("pool_min", 0),
        stats.get("pool_max", 0),
        stats.get("pool_size", 0)
    )

def get_pool_stats()->dict:
    return pool.get_stats()

async def close_pool()->None:
    logger.info("Closing DB connection pool...")
    await pool.close()
    logger.info("DB connection pool closed.")

_pool_opened = False

@asynccontextmanager
async def get_connection(
    autocommit:bool=True,
)->AsyncGenerator[psycopg.AsyncConnection, None]:
    global _pool_opened
    if not _pool_opened:
        await open_pool()
        _pool_opened = True
        
    async with pool.connection() as conn:
        await conn.set_autocommit(autocommit)
        yield conn