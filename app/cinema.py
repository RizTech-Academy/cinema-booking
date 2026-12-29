"""The Pune Cinemas data layer from Python: PostgreSQL decides, Redis helps.

Every function takes the connections it needs. The PostgreSQL connection must be
in autocommit mode, so that `conn.transaction()` is what begins and commits.
"""
from pathlib import Path

import psycopg

HOLD_SECONDS = 300
CACHE_SECONDS = 30
RELEASE_HOLD = (Path(__file__).parent.parent / "redis" / "release_hold.lua").read_text()

AVAILABLE = """
SELECT sc.total_seats - count(bs.seat_id)
FROM shows sh
JOIN screens sc ON sc.id = sh.screen_id
LEFT JOIN booking_seats bs ON bs.show_id = sh.id
WHERE sh.id = %s
GROUP BY sc.id
"""

SEATS = """
SELECT s.row_label || s.seat_num AS label, bs.seat_id IS NOT NULL AS booked
FROM shows sh
JOIN seats s ON s.screen_id = sh.screen_id
LEFT JOIN booking_seats bs ON bs.show_id = sh.id AND bs.seat_id = s.id
WHERE sh.id = %s
ORDER BY s.row_label, s.seat_num
"""

BOOK = """
WITH chosen AS (
  SELECT s.id AS seat_id FROM seats s
  WHERE s.screen_id = (SELECT screen_id FROM shows WHERE id = %(show)s)
    AND s.row_label || s.seat_num = ANY(%(seats)s)
), new_booking AS (
  INSERT INTO bookings (show_id, customer_id, amount_paise)
  SELECT sh.id, %(customer)s, count(*) * sh.price_paise
  FROM shows sh, chosen
  WHERE sh.id = %(show)s
  GROUP BY sh.id
  HAVING count(*) = %(wanted)s
  RETURNING id, show_id, amount_paise
), claimed AS (
  INSERT INTO booking_seats (booking_id, show_id, seat_id)
  SELECT nb.id, nb.show_id, c.seat_id FROM new_booking nb, chosen c
)
SELECT id, amount_paise FROM new_booking
"""


class SeatsUnavailable(Exception):
    """A seat does not exist, is held by somebody else, or is already sold."""


def hold_key(show_id, seat):
    return f"hold:show:{show_id}:seat:{seat}"


def hold_seat(cache, show_id, seat, customer_id):
    """True if the seat is now held for this customer, False if somebody has it."""
    owner = f"customer:{customer_id}"
    return bool(cache.set(hold_key(show_id, seat), owner, nx=True, ex=HOLD_SECONDS))


def release_hold(cache, show_id, seat, customer_id):
    """Release the hold only if it still belongs to this customer."""
    owner = f"customer:{customer_id}"
    return bool(cache.eval(RELEASE_HOLD, 1, hold_key(show_id, seat), owner))


def seat_map(conn, cache, show_id):
    """{'A1': 'free', 'A2': 'booked', 'A5': 'held', ...} in two round trips."""
    rows = conn.execute(SEATS, (show_id,)).fetchall()
    holds = cache.mget([hold_key(show_id, label) for label, _ in rows]) if rows else []
    return {
        label: "booked" if booked else "held" if hold else "free"
        for (label, booked), hold in zip(rows, holds)
    }


def seats_available(conn, cache, show_id):
    """Seats not yet sold, cache-aside. Holds are not counted."""
    key = f"avail:show:{show_id}"
    cached = cache.get(key)
    if cached is not None:
        return int(cached)
    row = conn.execute(AVAILABLE, (show_id,)).fetchone()
    if row is None:
        raise ValueError(f"no show {show_id}")
    cache.set(key, row[0], ex=CACHE_SECONDS)
    return row[0]


def paid_booking(conn, provider_ref):
    row = conn.execute(
        "SELECT booking_id FROM payments WHERE provider_ref = %s", (provider_ref,)
    ).fetchone()
    return row[0] if row else None


def book_paid_seats(conn, cache, show_id, customer_id, seats, provider_ref, paid_paise):
    """Handle a payment callback: the booking, its seats and the payment, or nothing.

    Safe to call twice with the same provider_ref: the second call returns the
    booking the first one made. An exception means the money must be refunded.
    """
    done = paid_booking(conn, provider_ref)
    if done:
        return done
    seats = sorted(set(seats))
    owner = f"customer:{customer_id}".encode()
    holds = cache.mget([hold_key(show_id, s) for s in seats]) if seats else []
    if any(hold not in (None, owner) for hold in holds):
        raise SeatsUnavailable("held by another customer")
    try:
        with conn.transaction():
            row = conn.execute(BOOK, {
                "show": show_id, "customer": customer_id, "seats": seats, "wanted": len(seats),
            }).fetchone()
            if row is None:
                raise SeatsUnavailable("no such seat")
            if row[1] != paid_paise:
                raise ValueError(f"paid {paid_paise} paise for seats costing {row[1]}")
            conn.execute(
                "INSERT INTO payments (booking_id, provider_ref, amount_paise) VALUES (%s, %s, %s)",
                (row[0], provider_ref, row[1]),
            )
    except psycopg.errors.UniqueViolation:
        done = paid_booking(conn, provider_ref)      # the same callback, a moment earlier
        if done:
            return done
        raise SeatsUnavailable("already sold") from None
    for seat in seats:                               # after the commit, tidy Redis
        release_hold(cache, show_id, seat, customer_id)
    cache.delete(f"avail:show:{show_id}")
    return row[0]


def cancel_booking(conn, cache, booking_id):
    """Cancel and free the seats. False if it was not a confirmed booking."""
    with conn.transaction():
        row = conn.execute(
            "UPDATE bookings SET status = 'cancelled' "
            "WHERE id = %s AND status = 'confirmed' RETURNING show_id",
            (booking_id,),
        ).fetchone()
        if row is None:
            return False
        conn.execute("DELETE FROM booking_seats WHERE booking_id = %s", (booking_id,))
    cache.delete(f"avail:show:{row[0]}")
    return True
