import os

import aiocqhttp
import nonebot
from nonebot import Message, MessageSegment, message_preprocessor
from nonebot.message import CanceledException

from .log import new_logger
from . import config

__version__ = '2.1.0'

_bot = None
HoshinoBot = nonebot.NoneBot
os.makedirs(os.path.expanduser('~/.hoshino'), exist_ok=True)
logger = new_logger('hoshino', config.DEBUG)

def init() -> HoshinoBot:
    global _bot
    monitor = None
    if 'su_admin_web' in config.MODULES_ON:
        from . import log
        from .web_admin.boot import Boot

        monitor = Boot(config.MODULES_ON, getattr(getattr(config, '__bot__', None), '__file__', None))
        log.enable_runtime_log()
    nonebot.init(config)
    _bot = nonebot.get_bot()
    _bot.finish = _finish

    from .log import error_handler, critical_handler
    nonebot.logger.addHandler(error_handler)
    nonebot.logger.addHandler(critical_handler)

    if monitor is not None:
        _bot.server_app.extensions['hoshino_admin_boot'] = monitor
        log.attach_runtime_log(_bot.server_app.logger)

    for module_name in config.MODULES_ON:
        directory = os.path.join(os.path.dirname(__file__), 'modules', module_name)
        prefix = f'hoshino.modules.{module_name}'
        if monitor is None:
            nonebot.load_plugins(directory, prefix)
        else:
            try:
                monitor.capture(module_name, directory, lambda: nonebot.load_plugins(directory, prefix))
            except OSError:
                monitor.missing(module_name)
                logger.exception('插件目录无法加载：%s', module_name)

    from . import msghandler

    if monitor is not None:
        _bot.server_app.before_serving(monitor.mark_ready)
    return _bot


async def _finish(event, message, **kwargs):
    if message:
        await _bot.send(event, message, **kwargs)
    raise CanceledException('ServiceFunc of HoshinoBot finished.')


def get_bot() -> HoshinoBot:
    if _bot is None:
        raise ValueError('HoshinoBot has not been initialized')
    return _bot


def get_self_ids():
    return _bot._wsr_api_clients.keys()


from . import R
from .service import Service, sucmd, priv
