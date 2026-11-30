"""Attach fitment, measurement, and supervised loan checks."""
from fastapi import APIRouter

from domain import loan_routes, stock_routes, sweep_routes

router = APIRouter()
for group in (stock_routes, sweep_routes, loan_routes):
    router.include_router(group.router)
