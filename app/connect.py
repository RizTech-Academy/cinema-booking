import os

import psycopg
import redis


def connect():
    conn = psycopg.connect(
        os.environ.get("DATABASE_URL", "postgresql://cinema:cinema@localhost:5434/cinema"),
        autocommit=True,
    )
    cache = redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6380/0"))
    return conn, cache
