"""Tie witnessed charge/discharge receipts to a separately measured unpowered rest."""
from datetime import timedelta

from pydantic import AwareDatetime, BaseModel, Field
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.segments import final_segment
from domain.stock import Ref, pack, tool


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


class LoadForm(BaseModel):
    code: Ref
    attached_at: AwareDatetime
    detached_at: AwareDatetime
    tool_code: Ref | None = None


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


def load(conn, code):
    row = conn.execute("SELECT * FROM pack_loads WHERE code=%s", (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Witnessed trial load not found")
    return row


def load_history(conn, pack_code):
    return conn.execute(
        "SELECT * FROM pack_loads WHERE pack_code=%s ORDER BY detached_at,code", (pack_code,),
    ).fetchall()


def measured_segment(conn, measurements, source):
    """Re-origin one sweep at its first no-load point after the last interrupting trial."""
    return final_segment(measurements["samples"], source["unloaded_at"], load_history(conn, source["pack_code"]))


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


def record_load(conn, code, form, actor):
    """Supplement the real attachment and detachment of a trial run between cooling rest."""
    battery = pack(conn, code, lock=True)
    now = conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
    if not form.attached_at < form.detached_at <= now:
        raise DomainError(409, "Actual trial attachment needs to follow no load ahead of the present")
    if form.tool_code is not None:
        fitment = tool(conn, form.tool_code)
        if battery["connector"] != fitment["connector"]:
            raise DomainError(409, "Battery and trial garden tool interfaces do not match")
    row = conn.execute(
        "INSERT INTO pack_loads(code,pack_code,attached_at,detached_at,tool_code,checked_by) "
        "VALUES (%s,%s,%s,%s,%s,%s) RETURNING *",
        (form.code, code, form.attached_at, form.detached_at, form.tool_code, actor)).fetchone()
    discard_cut_ranges(conn, code, form)
    return row


def discard_cut_ranges(conn, pack_code, form):
    """Void any scored envelope whose measured window the late load slices through."""
    rows = conn.execute(
        "SELECT s.code, s.samples, l.unloaded_at, "
        "EXISTS (SELECT 1 FROM clinic_loans c WHERE c.sweep_code=s.code) AS signed "
        "FROM rest_sweeps s JOIN charge_discharge_logs l ON l.code=s.log_code WHERE l.pack_code=%s",
        (pack_code,),
    ).fetchall()
    for row in rows:
        if row["signed"]:
            continue
        end = row["unloaded_at"] + timedelta(minutes=max(point["minute"] for point in row["samples"]))
        if row["unloaded_at"] < form.detached_at and form.attached_at < end:
            conn.execute("DELETE FROM fitted_rests WHERE sweep_code=%s", (row["code"],))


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
