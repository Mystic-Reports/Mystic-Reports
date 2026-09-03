import logging
import os
from logging.handlers import WatchedFileHandler

import odoo.tools.config as config

_LOGGER_NAME = "mystic_gs.api"
_configured = False


def get_gs_logger():

    global _configured
    logger = logging.getLogger(_LOGGER_NAME)
    if _configured:
        return logger

    if logfile := config.get("gs_logfile"):
        os.makedirs(os.path.dirname(logfile), exist_ok=True)

        handler = WatchedFileHandler(logfile, encoding="utf-8")
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(process)d:%(thread)d %(levelname)s %(message)s"
            )
        )

        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

    _configured = True
    return logger
