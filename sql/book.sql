-- The core operation: book specific seats for a show, as ONE atomic
-- statement — create the booking row AND claim every seat, together, or do
-- nothing. The amount is computed in the database from seat count x show
-- price, so the client cannot send a wrong one.
--
-- HAVING count(*) = 2 is the number of seats asked for. If any of them does not
-- exist on this screen, no booking is created and the result is INSERT 0 0:
-- the application must check that count.
--
-- Edit the show id, customer id, seat list and seat count to book other seats.
WITH chosen AS (
  SELECT s.id AS seat_id
  FROM seats s
  WHERE s.screen_id = (SELECT screen_id FROM shows WHERE id = 1)
    AND (s.row_label, s.seat_num) IN (('A',2), ('A',3))
),
new_booking AS (
  INSERT INTO bookings (show_id, customer_id, amount_paise)
  SELECT sh.id, 1, count(*) * sh.price_paise
  FROM shows sh, chosen
  WHERE sh.id = 1
  GROUP BY sh.id
  HAVING count(*) = 2
  RETURNING id, show_id
)
INSERT INTO booking_seats (booking_id, show_id, seat_id)
SELECT nb.id, nb.show_id, c.seat_id
FROM new_booking nb, chosen c;
