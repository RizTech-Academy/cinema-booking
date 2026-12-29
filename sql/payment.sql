-- Record a payment. Providers send the same callback more than once; the
-- UNIQUE provider_ref plus DO NOTHING makes the second one harmless.
INSERT INTO payments (booking_id, provider_ref, amount_paise)
VALUES (1, 'pay_7Hk2Qx', 50000)
ON CONFLICT (provider_ref) DO NOTHING;
