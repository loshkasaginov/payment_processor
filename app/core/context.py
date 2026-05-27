from contextvars import ContextVar, Token
from uuid import uuid4


_correlation_id_var: ContextVar[str] = ContextVar(
    "correlation_id",
    default="-",
)


def new_correlation_id() -> str:
    return str(uuid4())


def get_correlation_id() -> str:
    return _correlation_id_var.get()


def set_correlation_id(correlation_id: str) -> Token[str]:
    return _correlation_id_var.set(correlation_id)


def reset_correlation_id(token: Token[str]) -> None:
    _correlation_id_var.reset(token)