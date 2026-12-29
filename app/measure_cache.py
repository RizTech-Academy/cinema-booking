"""Did the cache help? Time the same reads with and without Redis.

The second test needs more data than the seed, so it adds 1,000 shows and
60,000 sold seats inside a transaction and rolls them back at the end.
"""
import json
import time

import cinema
from connect import connect

LISTING = """
SELECT sh.id, m.title, sc.name, sh.starts_at::text, sc.total_seats - count(bs.seat_id)
FROM shows sh
JOIN movies m ON m.id = sh.movie_id
JOIN screens sc ON sc.id = sh.screen_id
LEFT JOIN booking_seats bs ON bs.show_id = sh.id
GROUP BY sh.id, m.id, sc.id
ORDER BY sh.starts_at, sh.id
"""


def average_ms(call, times):
    started = time.perf_counter()
    for _ in range(times):
        call()
    return (time.perf_counter() - started) * 1000 / times


def report(name, without, with_cache):
    print(f"{name:<34}{without:>9.2f} ms {with_cache:>9.2f} ms {without / with_cache:>7.1f}x")


def listing():
    return conn.execute(LISTING).fetchall()


def cached_listing():
    cached = cache.get("measure:listing")
    if cached is not None:
        return json.loads(cached)
    rows = listing()
    cache.set("measure:listing", json.dumps(rows), ex=30)
    return rows


conn, cache = connect()
print(f"{'':<34}{'database':>12} {'cache':>12} {'faster':>8}")

cache.delete("avail:show:1")
direct = average_ms(lambda: conn.execute(cinema.AVAILABLE, (1,)).fetchone(), 2000)
cached = average_ms(lambda: cinema.seats_available(conn, cache, 1), 2000)
report("seats left, one show", direct, cached)

with conn.transaction(force_rollback=True):
    conn.execute("""
        INSERT INTO shows (movie_id, screen_id, starts_at, ends_at, price_paise)
        SELECT 1, 1, t, t + interval '3 hours', 25000
        FROM generate_series(1, 1000) g,
             LATERAL (SELECT timestamptz '2027-01-01 00:00+00' + g * interval '4 hours') AS x(t)
    """)
    conn.execute("""
        WITH b AS (
          INSERT INTO bookings (show_id, customer_id, amount_paise)
          SELECT id, 1, 1500000 FROM shows WHERE starts_at >= '2027-01-01'
          RETURNING id, show_id
        )
        INSERT INTO booking_seats (booking_id, show_id, seat_id)
        SELECT b.id, b.show_id, s.id FROM b, seats s WHERE s.screen_id = 1 AND s.seat_num <= 6
    """)
    conn.execute("ANALYZE")
    cache.delete("measure:listing")
    report("listing, 1,005 shows", average_ms(listing, 50), average_ms(cached_listing, 50))
    cache.delete("measure:listing")
