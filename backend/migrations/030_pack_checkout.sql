CREATE TABLE clinic_loans(code text PRIMARY KEY,pack_code text NOT NULL UNIQUE REFERENCES tool_packs(code),
    tool_code text NOT NULL REFERENCES garden_tools(code),sweep_code text NOT NULL UNIQUE REFERENCES fitted_rests(sweep_code),
    handoff_ref text NOT NULL UNIQUE,accepted_by text NOT NULL REFERENCES users(username),accepted_at timestamptz NOT NULL DEFAULT now(),
    evidence jsonb NOT NULL);
