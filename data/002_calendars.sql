BEGIN;
ALTER TABLE bookings ADD COLUMN IF NOT EXISTS calendar_id uuid;
CREATE UNIQUE INDEX IF NOT EXISTS one_slot_per_calendar
    ON bookings(calendar_id, slot_iso) WHERE calendar_id IS NOT NULL;
COMMIT;
