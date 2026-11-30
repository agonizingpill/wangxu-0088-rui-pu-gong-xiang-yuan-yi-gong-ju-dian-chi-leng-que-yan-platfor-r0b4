"""Build and store the fitted envelope for one physical rest sweep."""
from psycopg.types.json import Jsonb

from core.errors import DomainError
from core.jobs import enqueue
from domain.curve import calculate
from domain.stock import pack
from domain.sweeps import cycle, sweep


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
    prior = result(conn, code, required=False)
    if prior is not None:
        return prior
    if not measurements["no_load"]:
        raise DomainError(409, "Only witnessed no-load traces can establish a cooling range")
    estimate, lower, upper, digest, details = calculate(conn, measurements)
    actual = measurements["samples"][-1]["measured_c"]
    return conn.execute("INSERT INTO fitted_rests VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *",
                        (code, estimate, lower, upper, actual, Jsonb(details), digest)).fetchone()
