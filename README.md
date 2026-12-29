# cinema-booking

**The reference project for the [RizTech Academy](https://www.riztechacademy.com/learn) Database Foundation
capstone** — the data layer of "Pune Cinemas", a cinema ticket-booking system, built on **two databases on
purpose** because that is what real systems do.

- **PostgreSQL** is the source of truth: movies, shows, screens, seats, bookings, payments — with a `UNIQUE (show_id,
  seat_id)` constraint that makes **double-booking a seat impossible**, atomically, even under concurrency.
- **Redis** does the transient, fast, disposable work: **seat holds** during checkout (a key with a TTL that
  frees the seat automatically, and which only its owner can release), an **availability cache** (cache-aside, invalidated on booking), and a
  **rate limiter** (an atomic Lua counter).

That split — durable/authoritative data in PostgreSQL, transient/derived data in Redis — is the polyglot
design the course argues for. If Redis vanished, the system would be slower but never *wrong*.

## Run and verify it

Everything is verified against real PostgreSQL 16 and Redis 7 with one command (needs Docker):

```bash
./scripts/verify.sh
```

It starts the two databases, loads the schema and seed, then proves the whole design — **34 checks**,
including that a second customer **cannot** book a taken seat (both sequentially and in a true concurrent
race), that a seat which does not exist is refused, that cancelling frees the seats, that a repeated payment
callback is harmless, that the reads return the right numbers, and that the Redis holds, cache and rate limiter behave as
claimed.

To poke at it yourself:

```bash
docker compose up -d
docker compose exec -T db psql -U cinema -d cinema < sql/schema.sql
docker compose exec -T db psql -U cinema -d cinema < sql/seed.sql
docker compose exec -T db psql -U cinema -d cinema < sql/book.sql
docker compose exec -T db psql -U cinema -d cinema < sql/queries.sql
docker compose exec db psql -U cinema -d cinema      # a prompt of your own
docker compose exec cache redis-cli
docker compose down -v
```

`verify.sh` leaves the databases running with everything loaded, so after it you can skip the first two lines.
PostgreSQL is on port **5434** and Redis on **6380**, so they do not clash with the PostgreSQL you already run
for the course.

The same operations from Python, and the cache measured, with the databases running:

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r app/requirements.txt
python app/check.py                  # one booking from hold to cancellation
python app/measure_cache.py          # the same reads with and without Redis
```

## The library database, for modules 2 to 9

`library/` is not part of the capstone. It is the **Kothrud Community Library**, the sample data that modules 2
to 9 of the course query: 20 authors, 40 books, 28 members and 180 loans. "Today" in that data is 27 September
2026. Load it into a database of its own:

```bash
psql -U postgres -c "CREATE DATABASE library"
psql -U postgres -d library -f library/schema.sql
psql -U postgres -d library -f library/seed.sql
```

If your PostgreSQL is the course's `pg-course` container:

```bash
docker exec -i pg-course psql -U postgres -c "CREATE DATABASE library"
docker exec -i pg-course psql -U postgres -d library < library/schema.sql
docker exec -i pg-course psql -U postgres -d library < library/seed.sql
```

Loading `schema.sql` again drops the library tables and starts afresh. `make-seed.py` is the script that
generated `seed.sql`; you do not need to run it.

## What's inside

| Path | What it is |
|------|-----------|
| `sql/schema.sql` | The PostgreSQL schema — every table, `CHECK`/`UNIQUE`/foreign-key constraint, indexes, and the full-text index. The `UNIQUE (show_id, seat_id)` on `booking_seats` is the line that defeats double-booking. |
| `sql/seed.sql` | Realistic data — 3 screens, 330 seats (generated with `generate_series`), 5 movies, 5 shows, 4 customers. |
| `sql/book.sql` | The booking as **one atomic statement** (a CTE): create the booking and claim every seat together, or nothing, with the amount computed in the database. |
| `sql/cancel.sql` | Cancelling: the booking stays as history, its seat links go, so the seats can be sold again. |
| `sql/payment.sql` | Recording a payment so that a repeated callback is harmless. |
| `sql/queries.sql` | The reads: availability (`LEFT JOIN`), free seats (`NOT EXISTS`), the showtime listing (no N+1), full-text search, revenue (confirmed only), occupancy. |
| `redis/rate_limit.lua` | The atomic `INCR`+`EXPIRE` rate limiter. |
| `redis/release_hold.lua` | Releases a seat hold only if it is still yours. |
| `app/cinema.py` | The same layer from Python: holds, seat map, cached availability, booking on payment, cancelling. |
| `app/measure_cache.py` | Times the reads with and without the cache. |
| `scripts/verify.sh` | The full proof, run against real PostgreSQL + Redis. |
| `docker-compose.yml` | PostgreSQL 16 + Redis 7. |
| `library/` | The sample database for modules 2 to 9 (see above). |

## The one line that matters most

```sql
UNIQUE (show_id, seat_id)   -- on booking_seats
```

For any given show, each seat can be claimed **once**. A second attempt violates the constraint and the
database rejects it — not the application, the database, atomically. "Check if the seat is free, then book it"
in application code is a lost-update race; a database constraint closes that window for **every** code path.

## A note for learners

This is the finished capstone. Build it yourself by working through the five capstone lessons — design the
schema, prove the double-booking guarantee, write the queries, add the Redis tier — and compare with this repo
when you get stuck. Every file maps to a step in the course, and every choice is one you can defend from a
specific lesson.
