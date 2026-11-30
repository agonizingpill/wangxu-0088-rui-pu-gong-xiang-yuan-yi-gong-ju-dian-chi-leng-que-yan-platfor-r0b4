"""Tie witnessed charge/discharge receipts to a separately measured unpowered rest."""
from pydantic import AwareDatetime, BaseModel, Field
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.stock import Ref, pack


class CycleForm(BaseModel):
    code: Ref
    charge_ref: Ref
    discharge_ref: Ref
    charged_at: AwareDatetime
    unloaded_at: AwareDatetime


class Observation(BaseModel):
    minute: int = Field(ge=0, le=90)
    measured_c: float = Field(ge=0, le=100)


class SweepForm(BaseModel):
    code: Ref
    ambient_c: float = Field(ge=5, le=45)
    trace_ref: Ref
    samples: list[Observation] = Field(min_length=4, max_length=25)
    no_load: bool


def cycle(conn, code):
    row = conn.execute("SELECT * FROM charge_discharge_logs WHERE code=%s", (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Charge and discharge evidence not found")
    return row


def sweep(conn, code):
    row = conn.execute("SELECT * FROM rest_sweeps WHERE code=%s", (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Measured cooling sweep not found")
    return row


def record_cycle(conn, code, form, actor):
    pack(conn, code, lock=True)
    now = conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
    if not form.charged_at < form.unloaded_at <= now:
        raise DomainError(409, "Actual discharge needs to follow charge and precede the present")
    if form.charge_ref == form.discharge_ref:
        raise DomainError(409, "Distinct actual charge and discharge witness references are required")
    return conn.execute("INSERT INTO charge_discharge_logs VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *",
                        (form.code, code, form.charge_ref, form.discharge_ref,
                         form.charged_at, form.unloaded_at, actor)).fetchone()


def observe(conn, code, form, actor):
    facts = cycle(conn, code)
    pack(conn, facts["pack_code"], lock=True)
    marks = [point.minute for point in form.samples]
    if marks[0] != 0 or any(second <= first for first, second in zip(marks, marks[1:])):
        raise DomainError(422, "Rest observations start at zero and follow ordered times")
    duration = conn.execute("SELECT clock_timestamp()-%s AS elapsed", (facts["unloaded_at"],)).fetchone()["elapsed"]
    if duration.total_seconds() < marks[-1] * 60:
        raise DomainError(409, "The recorded rest interval has not elapsed since unloading")
    if form.samples[0].measured_c < form.ambient_c + 2:
        raise DomainError(422, "Cooling needs an observed starting temperature above ambient")
    return conn.execute(
        "INSERT INTO rest_sweeps(code,log_code,ambient_c,trace_ref,samples,no_load,recorded_by) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (form.code, code, form.ambient_c, form.trace_ref, Jsonb([row.model_dump() for row in form.samples]),
         form.no_load, actor),
    ).fetchone()
