"""Approve a healthy matching pack only after actual thermal and cycle evidence."""
from pydantic import AwareDatetime, BaseModel
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.evaluations import evaluate, result
from domain.stock import Ref, pack, tool
from domain.sweeps import cycle, measured_segment, record_load, sweep


class TrialLoad(BaseModel):
    code: Ref
    attached_at: AwareDatetime
    detached_at: AwareDatetime
    tool_code: Ref | None = None


class LoanForm(BaseModel):
    code: Ref
    tool_code: Ref
    sweep_code: Ref
    handoff_ref: Ref
    trial: TrialLoad | None = None


def receipt(conn, code):
    row = conn.execute("SELECT * FROM clinic_loans WHERE code=%s", (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Signed tool-pack loan not found")
    return row


def accept(conn, code, body, actor):
    battery = pack(conn, code, lock=True)
    fitment = tool(conn, body.tool_code)
    if battery["connector"] != fitment["connector"]:
        raise DomainError(409, "Battery and garden tool interfaces do not match")
    if body.trial is not None:
        record_load(conn, code, body.trial, actor)
        evaluate(conn, body.sweep_code)
    measurements = sweep(conn, body.sweep_code)
    witness = cycle(conn, measurements["log_code"])
    if witness["pack_code"] != code or witness["checked_by"] == actor or measurements["recorded_by"] == actor:
        raise DomainError(409, "Loan requires independent actual evidence from this physical pack")
    current = conn.execute(
        "SELECT s.code FROM rest_sweeps s JOIN charge_discharge_logs l ON l.code=s.log_code WHERE l.pack_code=%s "
        "ORDER BY l.unloaded_at DESC,s.recorded_at DESC,s.code LIMIT 1", (code,),
    ).fetchone()
    latest_cycle = conn.execute("SELECT max(unloaded_at) AS unloaded FROM charge_discharge_logs WHERE pack_code=%s", (code,)).fetchone()
    if current["code"] != body.sweep_code or witness["unloaded_at"] != latest_cycle["unloaded"]:
        raise DomainError(409, "A newer cooling attempt or exercise cycle exists")
    segment = measured_segment(conn, measurements, witness)
    if segment is None:
        raise DomainError(409, "The final no-load segment has no usable observation after the trial")
    points = segment["points"]
    recorded = measurements["samples"]
    if max(point["measured_c"] for point in recorded) > battery["bench_peak_limit"]:
        raise DomainError(409, "A recorded rest point exceeded this demonstration bench limit")
    if segment["minutes"] < battery["min_rest_minutes"] or not measurements["no_load"]:
        raise DomainError(409, "Pack remains in the cooling window")
    fitted = result(conn, body.sweep_code, required=body.trial is not None)
    if fitted is None or fitted["segment_digest"] != segment["digest"]:
        if body.trial is not None and fitted is not None:
            raise DomainError(409, "Measured segment changed after the scored range")
        fitted = evaluate(conn, body.sweep_code)
    if not fitted["lower_c"] <= fitted["observed_c"] <= min(fitted["upper_c"], battery["loan_temperature_ceiling"]):
        raise DomainError(409, "Measured final point exceeds the fitted or configured loan range")
    proof = {"trace": measurements["trace_ref"], "charge": witness["charge_ref"], "discharge": witness["discharge_ref"],
             "connector": battery["connector"], "training_digest": fitted["training_digest"],
             "expected_c": fitted["expected_c"], "range_c": [fitted["lower_c"], fitted["upper_c"]],
             "measured_c": fitted["observed_c"], "segment_start_at": segment["start_at"].isoformat(),
             "segment_start_minute": segment["start_minute"], "segment_minutes": segment["minutes"],
             "segment_digest": segment["digest"],
             "points": [{"minute": point["minute"], "measured_c": point["measured_c"]} for point in points]}
    return conn.execute(
        "INSERT INTO clinic_loans(code,pack_code,tool_code,sweep_code,handoff_ref,accepted_by,evidence) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (body.code, code, body.tool_code, body.sweep_code, body.handoff_ref, actor, Jsonb(proof)),
    ).fetchone()
