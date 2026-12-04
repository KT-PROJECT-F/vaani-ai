import logging
from collections.abc import Callable
from contextvars import ContextVar

from app.core.config import get_settings

request_id_context: ContextVar[str] = ContextVar("request_id", default="-")


class RequestIdLogRecordFactory:
    def __init__(self, factory: Callable[..., logging.LogRecord]) -> None:
        self.factory = factory

    def __call__(self, *args: object, **kwargs: object) -> logging.LogRecord:
        record = self.factory(*args, **kwargs)
        record.__dict__["request_id"] = request_id_context.get()
        return record


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.__dict__["request_id"] = request_id_context.get()
        return True


def setup_logging() -> None:
    record_factory = logging.getLogRecordFactory()
    if not isinstance(record_factory, RequestIdLogRecordFactory):
        logging.setLogRecordFactory(RequestIdLogRecordFactory(record_factory))

    logging.basicConfig(
        level=get_settings().log_level,
        format="%(asctime)s %(levelname)s %(name)s [request_id=%(request_id)s]: %(message)s",
    )

    for handler in logging.getLogger().handlers:
        handler.addFilter(RequestIdFilter())
