import json
import logging
import time

_logger = logging.getLogger("voicebot")


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")


def log_event(event: str, **fields: object) -> None:
    """Ghi một dòng log JSON: {"ts", "event", ...fields}."""
    record = {"ts": round(time.time(), 3), "event": event, **fields}
    _logger.info(json.dumps(record, ensure_ascii=False, default=str))
