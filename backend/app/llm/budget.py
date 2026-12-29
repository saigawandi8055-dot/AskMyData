"""Share a time budget across all model calls in a single operation."""
from contextvars import ContextVar
from functools import wraps
from time import monotonic

deadline: ContextVar[float | None] = ContextVar("llm_deadline", default=None)

def bounded_request(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        token = deadline.set(deadline.get() or monotonic() + 24.0)
        try:
            return function(*args, **kwargs)
        finally:
            deadline.reset(token)
    return wrapped
