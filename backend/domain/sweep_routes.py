"""Expose intake of real paired evidence and asynchronous envelope estimation."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import evaluations, sweeps

router = APIRouter(tags=["Cooling bench records"])


@router.post("/packs/{code}/loads", status_code=201)
def load(code: str, form: sweeps.LoadForm, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return sweeps.record_load(conn, code, form, actor["username"])


@router.get("/loads/{code}")
def read_load(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        return sweeps.load(conn, code)


@router.post("/packs/{code}/cycles", status_code=201)
def cycle(code: str, form: sweeps.CycleForm, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return sweeps.record_cycle(conn, code, form, actor["username"])


@router.get("/cycles/{code}")
def read_cycle(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        return sweeps.cycle(conn, code)


@router.post("/cycles/{code}/rest-sweeps", status_code=201)
def observe(code: str, form: sweeps.SweepForm, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return sweeps.observe(conn, code, form, actor["username"])


@router.get("/rest-sweeps/{code}")
def read(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        return sweeps.sweep(conn, code)


@router.post("/rest-sweeps/{code}/range", status_code=202)
def fit(code: str, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return {"job": evaluations.queue(conn, code)}


@router.get("/rest-sweeps/{code}/range")
def fitted(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        return evaluations.result(conn, code)
