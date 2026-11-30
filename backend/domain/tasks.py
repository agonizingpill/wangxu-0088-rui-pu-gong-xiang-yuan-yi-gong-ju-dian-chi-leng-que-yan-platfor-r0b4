"""Run cooling curve regression on durable worker jobs."""
from core.errors import DomainError
from domain.evaluations import evaluate


def run(conn, kind, payload):
    if kind == "fit_rest":
        return evaluate(conn, payload["code"])
    raise DomainError(422, "Unknown cooling model task")
