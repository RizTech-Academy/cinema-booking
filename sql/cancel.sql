-- Cancel booking 1 and free its seats, together. The booking row stays as
-- history; deleting its seat links is what lets the seats be sold again.
-- (ON DELETE CASCADE does not help: it fires only when the booking is DELETEd.)
BEGIN;
UPDATE bookings SET status = 'cancelled' WHERE id = 1 AND status = 'confirmed';
DELETE FROM booking_seats WHERE booking_id = 1;
COMMIT;
