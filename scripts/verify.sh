#!/usr/bin/env bash
# Verify the whole Pune Cinemas data layer against real PostgreSQL + Redis.
# Proves: the schema loads, a booking is atomic, DOUBLE-BOOKING IS IMPOSSIBLE
# (both sequentially and under true concurrency), a missing seat is refused, a
# cancelled seat can be sold again, a repeated payment is harmless, the reads are correct, and
# the Redis holds / cache / rate-limiter behave as the capstone claims.
#
# Requires docker compose. Run:  ./scripts/verify.sh
set -euo pipefail
cd "$(dirname "$0")/.."

# Run psql / redis-cli inside the compose containers, so no host clients are
# needed. -T disables TTY so we can pipe.
pg()  { docker compose exec -T db psql -U cinema -d cinema -v ON_ERROR_STOP=1 -qAt "$@"; }
pgf() { docker compose exec -T db psql -U cinema -d cinema "$@"; } # formatted, for humans
rc()  { docker compose exec -T cache redis-cli "$@"; }

# the booking statement from sql/book.sql, for any show, customer and seats
book() { # book SHOW CUSTOMER "('A',2), ('A',3)" SEAT_COUNT
  sed -e "s/WHERE id = 1)/WHERE id = $1)/" -e "s/WHERE sh.id = 1\$/WHERE sh.id = $1/" \
      -e "s/SELECT sh.id, 1,/SELECT sh.id, $2,/" \
      -e "s/IN (('A',2), ('A',3))/IN ($3)/" -e "s/HAVING count(\*) = 2/HAVING count(*) = $4/" sql/book.sql
}

pass=0; fail=0
check() { # check "label" "actual" "expected"
  if [ "$2" = "$3" ]; then echo "  PASS: $1"; pass=$((pass+1));
  else echo "  FAIL: $1 (got '$2', expected '$3')"; fail=$((fail+1)); fi
}

echo "== Starting PostgreSQL + Redis =="
docker compose up -d >/dev/null
# wait for health
for i in $(seq 1 30); do
  [ "$(docker compose ps db --format '{{.Health}}' 2>/dev/null)" = "healthy" ] &&
  [ "$(docker compose ps cache --format '{{.Health}}' 2>/dev/null)" = "healthy" ] && break
  sleep 2
done

echo "== Loading schema + seed (fresh) =="
pg -c 'DROP SCHEMA public CASCADE; CREATE SCHEMA public;' >/dev/null
pg -f /dev/stdin < sql/schema.sql >/dev/null
pg -f /dev/stdin < sql/seed.sql >/dev/null

echo "== Seed counts =="
check "movies"    "$(pg -c 'SELECT count(*) FROM movies;')"    "5"
check "seats"     "$(pg -c 'SELECT count(*) FROM seats;')"     "330"
check "shows"     "$(pg -c 'SELECT count(*) FROM shows;')"     "5"
check "customers" "$(pg -c 'SELECT count(*) FROM customers;')" "4"

echo "== Booking (atomic): customer 1 books A2, A3 for show 1 =="
pg -f /dev/stdin < sql/book.sql >/dev/null
check "booking amount_paise (2 x 25000)" "$(pg -c 'SELECT amount_paise FROM bookings WHERE id=1;')" "50000"
check "seats claimed for booking 1" \
  "$(pg -c "SELECT string_agg(s.row_label||s.seat_num, ',' ORDER BY s.seat_num) FROM booking_seats bs JOIN seats s ON s.id=bs.seat_id WHERE bs.booking_id=1;")" \
  "A2,A3"

echo "== Double-booking is refused (customer 2 tries A3, A4 for show 1) =="
set +e
ERR=$(docker compose exec -T db psql -U cinema -d cinema -v ON_ERROR_STOP=1 2>&1 <<SQL
$(book 1 2 "('A',3), ('A',4)" 2)
SQL
)
set -e
echo "$ERR" | grep -q "duplicate key value violates unique constraint" \
  && { echo "  PASS: second booking rejected with duplicate key"; pass=$((pass+1)); } \
  || { echo "  FAIL: expected a duplicate-key error, got: $ERR"; fail=$((fail+1)); }
# and the WHOLE transaction rolled back: A4 must still be free, no booking 2
check "no second booking row created" "$(pg -c 'SELECT count(*) FROM bookings;')" "1"
check "seat A4 still free (not half-booked)" \
  "$(pg -c "SELECT count(*) FROM booking_seats bs JOIN seats s ON s.id=bs.seat_id WHERE bs.show_id=1 AND s.row_label='A' AND s.seat_num=4;")" \
  "0"

echo "== True concurrency: two transactions race for seat B5 on show 2 =="
race() { # $1 = customer id; returns 0 if its booking committed
  docker compose exec -T db psql -U cinema -d cinema -v ON_ERROR_STOP=1 >/dev/null 2>&1 <<SQL
BEGIN;
$(book 2 "$1" "('B',5)" 1)
SELECT pg_sleep(0.3);
COMMIT;
SQL
}
race 3 & p1=$!
race 4 & p2=$!
r1=0; r2=0; wait $p1 || r1=$?; wait $p2 || r2=$?
winners=$(( (r1==0?1:0) + (r2==0?1:0) ))
check "exactly one concurrent booking for B5 won" "$winners" "1"
check "seat B5 booked exactly once (show 2)" \
  "$(pg -c "SELECT count(*) FROM booking_seats bs JOIN seats s ON s.id=bs.seat_id WHERE bs.show_id=2 AND s.row_label='B' AND s.seat_num=5;")" \
  "1"

echo "== A seat that does not exist is refused =="
check "A9 + A99: nothing booked" "$(book 1 3 "('A',9), ('A',99)" 2 | pg -f /dev/stdin; pg -c 'SELECT count(*) FROM bookings WHERE customer_id=3 AND show_id=1;')" "0"

echo "== The schema refuses nonsense =="
refused() { # refused "label" "SQL" "text expected in the error"
  local out; out=$(pg -c "$2" 2>&1) && out="accepted: $out"
  if echo "$out" | grep -q "$3"; then echo "  PASS: $1"; pass=$((pass+1));
  else echo "  FAIL: $1 ($out)"; fail=$((fail+1)); fi
}
refused "a seat link cannot name a different show from its booking" \
  "INSERT INTO booking_seats VALUES (1, 5, 50);" "booking_seats_booking_id_show_id_fkey"
refused "two shows cannot overlap on one screen" \
  "INSERT INTO shows (movie_id,screen_id,starts_at,ends_at,price_paise) VALUES (2,1,'2026-09-28 14:00+00','2026-09-28 17:00+00',25000);" \
  "exclusion constraint"
refused "a booking cannot be for nothing" \
  "INSERT INTO bookings (show_id,customer_id,amount_paise) VALUES (1,1,0);" "check constraint"

echo "== A repeated payment callback is harmless =="
pg -f /dev/stdin < sql/payment.sql
pg -f /dev/stdin < sql/payment.sql
check "the same provider_ref twice gives one payment" "$(pg -c 'SELECT count(*), sum(amount_paise) FROM payments;')" "1|50000"

echo "== Reads =="
check "availability for show 1 (100 - 2 booked)" \
  "$(pg -c 'SELECT sc.total_seats - count(bs.seat_id) FROM shows sh JOIN screens sc ON sc.id=sh.screen_id LEFT JOIN booking_seats bs ON bs.show_id=sh.id WHERE sh.id=1 GROUP BY sc.total_seats;')" \
  "98"
check "empty show 3 still returns a row (LEFT JOIN), available=80" \
  "$(pg -c 'SELECT sc.total_seats - count(bs.seat_id) FROM shows sh JOIN screens sc ON sc.id=sh.screen_id LEFT JOIN booking_seats bs ON bs.show_id=sh.id WHERE sh.id=3 GROUP BY sc.total_seats;')" \
  "80"
check "full-text search 'ladies' finds Laapataa Ladies" \
  "$(pg -c "SELECT title FROM movies WHERE to_tsvector('english',title) @@ plainto_tsquery('english','ladies');")" \
  "Laapataa Ladies"
check "revenue for Laapataa Ladies (confirmed): 500.00" \
  "$(pg -c "SELECT round(sum(b.amount_paise)/100.0,2) FROM bookings b JOIN shows sh ON sh.id=b.show_id JOIN movies m ON m.id=sh.movie_id WHERE b.status='confirmed' AND m.title='Laapataa Ladies';")" \
  "500.00"
echo "  (every query in sql/queries.sql, for the eye:)"
pgf -v ON_ERROR_STOP=1 -f /dev/stdin < sql/queries.sql

echo "== Cancelling frees the seats =="
pg -f /dev/stdin < sql/cancel.sql
check "booking 1 kept, as cancelled" "$(pg -c 'SELECT status FROM bookings WHERE id=1;')" "cancelled"
check "all 100 seats available again" \
  "$(pg -c 'SELECT sc.total_seats - count(bs.seat_id) FROM shows sh JOIN screens sc ON sc.id=sh.screen_id LEFT JOIN booking_seats bs ON bs.show_id=sh.id WHERE sh.id=1 GROUP BY sc.id;')" \
  "100"
book 1 2 "('A',2), ('A',3)" 2 | pg -f /dev/stdin
check "A2 and A3 sold to customer 2" "$(pg -c 'SELECT count(*) FROM booking_seats bs JOIN bookings b ON b.id=bs.booking_id WHERE b.customer_id=2 AND b.show_id=1;')" "2"

echo "== Redis: seat hold (SET NX EX) — race-free, self-expiring =="
rc FLUSHALL >/dev/null
check "customer 2 holds A5 (NX)"     "$(rc SET hold:show:1:seat:A5 customer:2 NX EX 300)" "OK"
check "hold TTL is set (1 to 300)"   "$([ "$(rc TTL hold:show:1:seat:A5)" -gt 0 ] && echo yes || echo no)" "yes"
check "customer 3 REFUSED (NX, held)" "$(rc SET hold:show:1:seat:A5 customer:3 NX EX 300)" ""
rc SET hold:show:1:seat:A6 customer:2 NX EX 1 >/dev/null
sleep 1.3
check "hold A6 expired on its own"   "$(rc EXISTS hold:show:1:seat:A6)"                     "0"

RELEASE=$(cat redis/release_hold.lua)
check "customer 3 cannot release it"  "$(rc EVAL "$RELEASE" 1 hold:show:1:seat:A5 customer:3)" "0"
check "customer 2 can"                "$(rc EVAL "$RELEASE" 1 hold:show:1:seat:A5 customer:2)" "1"

echo "== Redis: availability cache (cache-aside + delete-on-write) =="
rc SET avail:show:1 98 EX 30 >/dev/null
check "cache hit returns 98"         "$(rc GET avail:show:1)"                               "98"
rc DEL avail:show:1 >/dev/null
check "cache miss after invalidation" "$(rc EXISTS avail:show:1)"                           "0"

echo "== Redis: rate limiter (atomic Lua INCR+EXPIRE) =="
rc DEL rl:book:customer:2 >/dev/null
LUA=$(cat redis/rate_limit.lua)
c1=$(rc EVAL "$LUA" 1 rl:book:customer:2 60)
for _ in 2 3 4 5; do last=$(rc EVAL "$LUA" 1 rl:book:customer:2 60); done
sixth=$(rc EVAL "$LUA" 1 rl:book:customer:2 60)
check "first attempt counts 1"       "$c1"    "1"
check "sixth attempt counts 6 (>5 limit -> reject)" "$sixth" "6"
check "counter key has an expiry set" "$([ "$(rc TTL rl:book:customer:2)" -gt 0 ] && echo yes || echo no)" "yes"

echo
echo "==================== RESULT: $pass passed, $fail failed ===================="
[ "$fail" -eq 0 ]
