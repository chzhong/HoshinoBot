import asyncio

from hoshino import restart as restart_control
from hoshino.service import sucmd
from hoshino.typing import CommandSession


_restart_lock = asyncio.Lock()


@sucmd('restart', aliases=('reload', 'reboot', '重启', '重载'))
async def restart(session: CommandSession):
    if not restart_control.enabled:
        await session.send('当前进程未由支持重启的 Docker 启动脚本托管。')
        return

    if _restart_lock.locked() or restart_control.requested:
        await session.send('HoshinoBot 已在重启流程中。')
        return

    async with _restart_lock:
        await asyncio.wait_for(session.send('正在重启 HoshinoBot，请稍候。'), timeout=5)
        restart_control.request_restart()
