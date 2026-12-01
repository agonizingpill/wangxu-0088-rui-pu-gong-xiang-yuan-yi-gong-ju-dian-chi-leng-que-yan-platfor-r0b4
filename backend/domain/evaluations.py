"""Build and store the fitted envelope for the final no-load segment of one rest sweep."""
from psycopg.types.json import Jsonb

from core.errors import DomainError
from core.jobs import enqueue
from domain.curve import calculate
from domain.stock import pack
from domain.sweeps import cycle, measured_segment, sweep


def result(conn, code, *, required=True):
    row = conn.execute("SELECT * FROM fitted_rests WHERE sweep_code=%s", (code,)).fetchone()
    if required and row is None:
        raise DomainError(409, "Actual rest sweep still needs an evaluated range")
    return row


def queue(conn, code):
    sweep(conn, code)
    return enqueue(conn, "fit_rest", {"code": code})


def evaluate(conn, code):
    measurements = sweep(conn, code)
    source = cycle(conn, measurements["log_code"])
    pack(conn, source["pack_code"], lock=True)
    if not measurements["no_load"]:
        raise DomainError(409, "Only witnessed no-load traces can establish a cooling range")
    segment = measured_segment(conn, measurements, source)
    if segment is None or len(segment["points"]) < 2:
        raise DomainError(409, "The final no-load segment needs its own ordered observations")
    prior = result(conn, code, required=False)
    signed = conn.execute("SELECT 1 FROM clinic_loans WHERE sweep_code=%s", (code,)).fetchone()
    if prior is not None:
        if prior["segment_digest"] == segment["digest"]:
            return prior
        if signed:
            raise DomainError(409, "A signed loan keeps the scored range from its own segment")
        conn.execute("DELETE FROM fitted_rests WHERE sweep_code=%s", (code,))
    estimate, lower, upper, digest, details = calculate(conn, measurements["ambient_c"], segment["points"])
    actual = segment["points"][-1]["measured_c"]
    return conn.execute(
        "INSERT INTO fitted_rests(sweep_code,expected_c,lower_c,upper_c,observed_c,metrics,training_digest,"
        "segment_start_at,segment_start_minute,segment_minutes,segment_digest) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (code, estimate, lower, upper, actual, Jsonb(details), digest,
         segment["start_at"], segment["start_minute"], segment["minutes"], segment["digest"]),
    ).fetchone()
