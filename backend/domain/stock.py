"""Maintain garden tool fitments and independent bench settings on each pack."""
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from core.errors import DomainError

Ref = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Z0-9-]{3,35}$")]


class ToolForm(BaseModel):
    code: Ref
    label: str = Field(min_length=3, max_length=96)
    connector: Ref


class PackForm(BaseModel):
    code: Ref
    connector: Ref
    min_rest_minutes: int = Field(ge=1, le=90)
    bench_peak_limit: float = Field(ge=15, le=100)
    loan_temperature_ceiling: float = Field(ge=10, le=75)


def tool(conn, code):
    row = conn.execute("SELECT * FROM garden_tools WHERE code=%s", (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Garden tool not found")
    return row


def pack(conn, code, *, lock=False):
    sql = "SELECT * FROM tool_packs WHERE code=%s"
    row = conn.execute(sql + (" FOR UPDATE" if lock else ""), (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Garden tool power pack not found")
    return row


def record_tool(conn, form):
    return conn.execute("INSERT INTO garden_tools VALUES (%s,%s,%s) RETURNING *",
                        (form.code, form.label, form.connector)).fetchone()


def record_pack(conn, form):
    if form.loan_temperature_ceiling >= form.bench_peak_limit:
        raise DomainError(422, "Loan ceiling must be below this bench's peak limit")
    return conn.execute("INSERT INTO tool_packs VALUES (%s,%s,%s,%s,%s) RETURNING *",
                        (form.code, form.connector, form.min_rest_minutes,
                         form.bench_peak_limit, form.loan_temperature_ceiling)).fetchone()
