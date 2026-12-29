-- Release a seat hold only if it is still yours. A plain DEL would remove
-- another customer's hold if yours had expired and they had taken the seat.
--   KEYS[1] = the hold key (e.g. hold:show:1:seat:A5)
--   ARGV[1] = the owner    (e.g. customer:2)
-- Returns 1 if released, 0 if the hold was gone or belonged to someone else.
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('DEL', KEYS[1])
end
return 0
