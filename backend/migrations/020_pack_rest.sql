CREATE TABLE charge_discharge_logs(code text PRIMARY KEY,pack_code text NOT NULL REFERENCES tool_packs(code),
    charge_ref text NOT NULL UNIQUE,discharge_ref text NOT NULL UNIQUE,charged_at timestamptz NOT NULL,
    unloaded_at timestamptz NOT NULL CHECK(unloaded_at>charged_at),checked_by text NOT NULL REFERENCES users(username));
CREATE TABLE rest_sweeps(code text PRIMARY KEY,log_code text NOT NULL REFERENCES charge_discharge_logs(code),
    ambient_c float NOT NULL,trace_ref text NOT NULL UNIQUE,samples jsonb NOT NULL CHECK(jsonb_typeof(samples)='array'),
    no_load boolean NOT NULL,recorded_by text NOT NULL REFERENCES users(username),recorded_at timestamptz NOT NULL DEFAULT clock_timestamp());
CREATE TABLE rest_history(code text PRIMARY KEY,minute_mark int NOT NULL CHECK(minute_mark>=0),ambient_c float NOT NULL,
    start_rise float NOT NULL CHECK(start_rise>0),remaining_ratio float NOT NULL);
CREATE TABLE fitted_rests(sweep_code text PRIMARY KEY REFERENCES rest_sweeps(code),expected_c float NOT NULL,
    lower_c float NOT NULL,upper_c float NOT NULL,observed_c float NOT NULL,metrics jsonb NOT NULL,
    training_digest text NOT NULL CHECK(length(training_digest)=64));
