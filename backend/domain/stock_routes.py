"""Expose physical tool interfaces and pack training-stand settings."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import stock

router = APIRouter(tags=["Tool and pack fitments"])


@router.post("/garden-tools", status_code=201)
def add_tool(form: stock.ToolForm, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return stock.record_tool(conn, form)


@router.get("/garden-tools/{code}")
def tool_spec(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        return stock.tool(conn, code)


@router.post("/packs", status_code=201)
def add_pack(form: stock.PackForm, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return stock.record_pack(conn, form)


@router.get("/packs/{code}")
def pack_spec(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        return stock.pack(conn, code)
