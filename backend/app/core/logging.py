import logging
from contextvars import ContextVar

from app.core.config import get_settings

request_id_context: ContextVar[str] = ContextVar("request_id", default="-")


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.__dict__["request_id"] = request_id_context.get()
        return True


def setup_logging() -> None:
    logging.basicConfig(
        level=get_settings().log_level,
        format="%(asctime)s %(levelname)s %(name)s [request_id=%(request_id)s]: %(message)s",
    )

    for handler in logging.getLogger().handlers:
        handler.addFilter(RequestIdFilter())
