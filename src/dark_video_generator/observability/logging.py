"""Logs estruturados do projeto (mesmo padrão do AI Video Factory)."""

from __future__ import annotations

import logging

LOGGER_NAME = "dark_video_generator"


def get_logger(name: str = LOGGER_NAME) -> logging.Logger:
    """Devolve o logger do projeto (configuração mínima, sem duplicar handlers)."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger
