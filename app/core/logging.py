import logging
import sys

from app.core.context import get_correlation_id


_IS_CONFIGURED = False


def setup_logging(level: str = "INFO") -> None:
    global _IS_CONFIGURED

    if not _IS_CONFIGURED:
        old_factory = logging.getLogRecordFactory()

        def record_factory(*args, **kwargs):
            record = old_factory(*args, **kwargs)
            record.correlation_id = get_correlation_id()
            return record

        logging.setLogRecordFactory(record_factory)
        _IS_CONFIGURED = True

    logging.basicConfig(
        level=level.upper(),
        stream=sys.stdout,
        format=(
            "%(asctime)s "
            "%(levelname)-8s "
            "correlation_id=%(correlation_id)s "
            "logger=%(name)s "
            "%(message)s"
        ),
        force=True,
    )