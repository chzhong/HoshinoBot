import asyncio

import hoshino
from hoshino import restart

bot = hoshino.init()
app = bot.asgi

if __name__ == '__main__':
    restart.enable_if_supervised()
    bot.run(use_reloader=False, loop=asyncio.get_event_loop())
    if restart.requested:
        raise SystemExit(restart.RESTART_EXIT_CODE)
