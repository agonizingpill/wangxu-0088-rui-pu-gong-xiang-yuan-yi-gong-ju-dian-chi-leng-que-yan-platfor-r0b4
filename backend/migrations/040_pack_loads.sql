CREATE TABLE pack_loads(code text PRIMARY KEY,pack_code text NOT NULL REFERENCES tool_packs(code),
    attached_at timestamptz NOT NULL,detached_at timestamptz NOT NULL,CHECK(detached_at>attached_at),
    tool_code text REFERENCES garden_tools(code),checked_by text NOT NULL REFERENCES users(username),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp());
CREATE INDEX pack_loads_by_pack ON pack_loads(pack_code,detached_at);
ALTER TABLE fitted_rests ADD COLUMN segment_start_at timestamptz,
    ADD COLUMN segment_start_minute int,ADD COLUMN segment_minutes int,ADD COLUMN segment_digest text;
