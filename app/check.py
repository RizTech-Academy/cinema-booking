"""Walk one booking through the Python layer. Uses show 4, and tidies up after itself."""
import cinema
from connect import connect

SHOW = 4
conn, cache = connect()


def refused(*args):
    try:
        cinema.book_paid_seats(conn, cache, SHOW, *args)
    except (cinema.SeatsUnavailable, ValueError):
        return True
    return False


assert cinema.hold_seat(cache, SHOW, "C1", 2)
assert cinema.hold_seat(cache, SHOW, "C2", 2)
assert not cinema.hold_seat(cache, SHOW, "C1", 3), "a held seat cannot be held again"
assert not cinema.release_hold(cache, SHOW, "C1", 3), "nobody can release your hold"
assert cinema.seat_map(conn, cache, SHOW)["C1"] == "held"
assert refused(3, ["C1"], "check_x", 40000), "somebody else holds it"
assert refused(2, ["C1", "C2"], "check_x", 1), "the wrong amount"

before = cinema.seats_available(conn, cache, SHOW)
booking = cinema.book_paid_seats(conn, cache, SHOW, 2, ["C1", "C2"], "check_1", 80000)
again = cinema.book_paid_seats(conn, cache, SHOW, 2, ["C1", "C2"], "check_1", 80000)
assert booking == again, "a repeated callback makes no second booking"
assert cinema.seat_map(conn, cache, SHOW)["C1"] == "booked"
assert cinema.seats_available(conn, cache, SHOW) == before - 2, "the cache was invalidated"

assert refused(3, ["C1"], "check_2", 40000), "already sold"
assert refused(3, ["C3", "Z99"], "check_2", 80000), "no such seat"

assert cinema.cancel_booking(conn, cache, booking)
assert cinema.seat_map(conn, cache, SHOW)["C1"] == "free"
assert cinema.seats_available(conn, cache, SHOW) == before

conn.execute("DELETE FROM payments WHERE booking_id = %s", (booking,))
conn.execute("DELETE FROM bookings WHERE id = %s", (booking,))
print("Python layer: all checks passed")
