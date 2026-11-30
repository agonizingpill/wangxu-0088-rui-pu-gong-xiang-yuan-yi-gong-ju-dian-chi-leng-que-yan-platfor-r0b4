"""Expose independent fitment and real cooling loan verification."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import loans

router = APIRouter(tags=["Independent pack lending"])


@router.post("/packs/{code}/loans", status_code=201)
def verify(code: str, form: loans.LoanForm, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return loans.accept(conn, code, form, actor["username"])


@router.get("/loans/{code}")
def issue(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        return loans.receipt(conn, code)
