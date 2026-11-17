"""Log fora do callback de áudio.

O callback nunca escreve em disco. Os demais fios publicam registros numa
fila; um fio próprio grava o arquivo.
"""

from __future__ import annotations

import logging
import logging.handlers
import queue
from pathlib import Path

_listener: logging.handlers.QueueListener | None = None


def setup_logging(log_dir: Path) -> logging.Logger:
    global _listener
    log_dir.mkdir(parents=True, exist_ok=True)
    log_queue: queue.Queue = queue.Queue(-1)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = logging.handlers.RotatingFileHandler(
        log_dir / "click_guide.log",
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.WARNING)
    stream_handler.setFormatter(formatter)

    if _listener is not None:
        _listener.stop()
    _listener = logging.handlers.QueueListener(
        log_queue, file_handler, stream_handler, respect_handler_level=True
    )
    _listener.start()

    logger = logging.getLogger("click_guide")
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(logging.handlers.QueueHandler(log_queue))
    return logger


def shutdown_logging() -> None:
    global _listener
    if _listener is not None:
        _listener.stop()
        _listener = None
