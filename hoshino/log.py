import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys

os.makedirs('./log', exist_ok=True)
_error_log_file = os.path.expanduser('./log/error.log')
_critical_log_file = os.path.expanduser('./log/critical.log')

formatter = logging.Formatter('[%(asctime)s %(name)s] %(levelname)s: %(message)s')
default_handler = logging.StreamHandler(sys.stdout)
default_handler.setFormatter(formatter)
error_handler = logging.FileHandler(_error_log_file, encoding='utf8')
error_handler.setLevel(logging.ERROR)
error_handler.setFormatter(formatter)
critical_handler = logging.FileHandler(_critical_log_file, encoding='utf8')
critical_handler.setLevel(logging.CRITICAL)
critical_handler.setFormatter(formatter)
RUNTIME_PATH = Path('./log/runtime.log')
runtime_handler = None


class _RuntimeFilter(logging.Filter):
    def filter(self, record):
        # A service logger can propagate the same record to another attached logger.
        if getattr(record, '_hoshino_web_logged', False):
            return False
        if 'HoshinoBot 管理后台验证码' in record.getMessage():
            return False
        record._hoshino_web_logged = True
        return True


def enable_runtime_log():
    global runtime_handler
    if runtime_handler is None:
        runtime_handler = RotatingFileHandler(
            RUNTIME_PATH, maxBytes=2 * 1024 * 1024, backupCount=3, encoding='utf-8', delay=True)
        runtime_handler.setLevel(logging.INFO)
        runtime_handler.setFormatter(formatter)
        runtime_handler.addFilter(_RuntimeFilter())
    for name in ('hoshino', 'nonebot', 'quart.app', 'hypercorn.error', 'hypercorn.access'):
        logging.getLogger(name).addHandler(runtime_handler)
    logging.getLogger().addHandler(runtime_handler)


def attach_runtime_log(logger):
    if runtime_handler is not None:
        logger.addHandler(runtime_handler)


def new_logger(name, debug=True):
    logger = logging.getLogger(name)
    logger.addHandler(default_handler)
    logger.addHandler(error_handler)
    logger.addHandler(critical_handler)
    attach_runtime_log(logger)
    logger.setLevel(logging.DEBUG if debug else logging.INFO)
    return logger
