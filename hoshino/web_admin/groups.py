"""OneBot group membership lookup and group-scoped Service controls."""

import asyncio
import time

from aiocqhttp.exceptions import ActionFailed, Error as OneBotError
from quart import abort, jsonify, redirect, request

from hoshino import Service, get_self_ids, priv

from .auth import group_id, is_superuser, json_body
from .http import Panel


ROLE = {'admin': priv.ADMIN, 'administrator': priv.ADMIN, 'owner': priv.OWNER}
LOOKUP_ERRORS = (OneBotError, OSError, asyncio.TimeoutError)


class Groups:
    def __init__(self, bot, connected=get_self_ids):
        self.bot = bot
        self.connected = connected
        self.slots = asyncio.Semaphore(4)
        self.cached = ((), 0, {}, False)
        self.lock = asyncio.Lock()

    def bots(self):
        return tuple(sorted(self.connected()))

    async def _call(self, action, *, strict=False, **kwargs):
        async with self.slots:
            try:
                return await asyncio.wait_for(action(**kwargs), timeout=1.5)
            except ActionFailed:
                return None
            except LOOKUP_ERRORS:
                if strict:
                    raise
                return None

    async def directory(self, *, refresh=False):
        async with self.lock:
            bots = self.bots()
            previous, until, groups, complete = self.cached
            if not refresh and previous == bots and time.monotonic() < until:
                return groups, complete
            responses = await asyncio.gather(*(self._call(self.bot.get_group_list, self_id=sid)
                                               for sid in bots))
            groups = {}
            complete = bool(bots)
            for sid, rows in zip(bots, responses):
                if not isinstance(rows, list):
                    complete = False
                    continue
                for row in rows:
                    if isinstance(row, dict) and isinstance(row.get('group_id'), int):
                        gid = row['group_id']
                        data = groups.setdefault(gid, (str(row.get('group_name') or gid), []))
                        data[1].append(sid)
            self.cached = bots, time.monotonic() + (30 if complete else 3), groups, complete
            return groups, complete

    async def role(self, qq, gid, bots=None, *, strict=False):
        is_su = is_superuser(qq)
        if not is_su and priv.check_block_user(qq):
            return None
        if gid == 'all':
            return (priv.SUPERUSER, next(iter(self.bots()), None)) if is_su else None
        if is_su:
            groups, _ = await self.directory()
            if gid in groups:
                return priv.SUPERUSER, groups[gid][1][0]
            return None
        for sid in bots if bots is not None else self.bots():
            data = await self._call(self.bot.get_group_member_info, self_id=sid, group_id=gid,
                                    user_id=qq, no_cache=True, strict=strict)
            if (isinstance(data, dict) and data.get('user_id') == qq and data.get('group_id') == gid):
                level = ROLE.get(data.get('role'))
                if level:
                    return level, sid
        return None

    async def authorize(self, qq, gid):
        try:
            role = await asyncio.wait_for(self.role(qq, gid), timeout=3)
        except asyncio.TimeoutError:
            return None
        return role[1] if role else None

    async def check(self, qq, gid):
        try:
            role = await asyncio.wait_for(self.role(qq, gid), timeout=3)
        except asyncio.TimeoutError:
            abort(503, '群权限查询超时。')
        if not role:
            abort(403, '您没有该群的管理权限，或机器人未连接。')
        return role[0]

    async def choices(self, qq, *, refresh=False):
        async def discover():
            groups, complete = await self.directory(refresh=refresh)
            if is_superuser(qq):
                return {'manual': not complete, 'groups': self._rows(groups, groups)}
            if not complete or len(groups) > 12:
                return {'manual': True, 'groups': []}
            roles = await asyncio.gather(*(self.role(qq, gid, group[1], strict=True) for gid, group in groups.items()),
                                         return_exceptions=True)
            if any(isinstance(role, BaseException) for role in roles):
                return {'manual': True, 'groups': []}
            return {'manual': False, 'groups': self._rows(
                groups, [gid for gid, role in zip(groups, roles) if role])}

        try:
            return await asyncio.wait_for(discover(), timeout=3)
        except asyncio.TimeoutError:
            return {'manual': True, 'groups': []}

    @staticmethod
    def _rows(groups, ids):
        return [{'id': str(gid), 'name': groups[gid][0]} for gid in sorted(ids)]


def register(bot, policy):
    directory = Groups(bot)
    panel = Panel('group', '/group_admin', bot, policy, 7200, directory.authorize,
                  lambda session: f'/group_admin/{session.group}')
    routes = panel.routes

    @routes.get('')
    @routes.get('/')
    async def landing():
        _, session = panel.current(required=False)
        if session:
            return redirect(f'/group_admin/{session.group}')
        return await panel.html()

    @routes.get('/<gid>')
    async def page(gid):
        selected = group_id(gid)
        if str(selected) != gid:
            return redirect(f'/group_admin/{selected}')
        _, session = panel.current(required=False)
        if session:
            await directory.check(session.user, selected)
            panel.current()
            session.group = selected
        return await panel.html(group=str(selected), logged_in=bool(session))

    @routes.get('/api/groups')
    async def choices():
        _, session = panel.current(touch=True)
        return jsonify(await directory.choices(session.user, refresh=request.args.get('refresh') == '1'))

    @routes.get('/api/<gid>/services')
    async def services(gid):
        _, session = panel.current(touch=True)
        selected = group_id(gid)
        if selected == 'all':
            abort(400, '请选择一个群。')
        level = await directory.check(session.user, selected)
        panel.current()
        services = Service.get_loaded_services().values()
        return jsonify(services=[{
            'name': service.name, 'enabled': service.check_enabled(selected),
            'hidden': not service.visible, 'editable': level >= service.manage_priv,
        } for service in sorted(services, key=lambda sv: (not sv.check_enabled(selected), sv.name))])

    @routes.post('/api/<gid>/services')
    async def change(gid):
        _, session = panel.current(touch=True, csrf=True)
        selected = group_id(gid)
        body = await json_body()
        enabled = body.get('enabled')
        name = body.get('name')
        if selected == 'all' or not isinstance(name, str) or not isinstance(enabled, bool):
            abort(400, '请选择一个群和有效的服务开关。')
        level = await directory.check(session.user, selected)
        panel.current(csrf=True)
        service = Service.get_loaded_services().get(name)
        if service is None:
            abort(404, '没有这个已加载的服务。')
        if level < service.manage_priv:
            abort(403, '权限不足，无法管理该服务。')
        try:
            (service.set_enable if enabled else service.set_disable)(selected)
        except OSError:
            abort(503, '服务配置写入失败。')
        return jsonify(enabled=service.check_enabled(selected))

    bot.server_app.register_blueprint(routes)
