"""Superuser-only configuration, process controls, and runtime logs."""

import asyncio
import json
from pathlib import Path

from quart import Response, abort, jsonify, request

from hoshino import config, get_self_ids, log, logger, restart

from .auth import admin_origin, is_superuser, json_body, read_cookie, set_cookie
from .http import Panel
from .module_config import ConfigError, ModuleConfig, ModuleStore, StaleConfig, digest
from .operations import RECEIPT_TTL, RestartReceipts, read_logs


RECEIPT_COOKIE = 'hoshino-restart-receipt'
STATUS_PATH = '/admin/api/restart/status'


async def config_operation(action, *args):
    try:
        return await asyncio.to_thread(action, *args)
    except StaleConfig as error:
        abort(409, str(error))
    except ConfigError as error:
        abort(422, str(error))
    except OSError:
        logger.exception('无法读取或写入插件配置')
        abort(503, '无法读取或写入配置或插件目录。')


def register(bot, policy, *, store=None, receipts=None, connected=get_self_ids):
    if store is None:
        config_path = Path(config.__bot__.__file__).resolve()
        store = ModuleStore(config_path, Path(__file__).resolve().parents[1] / 'modules',
                            required=getattr(config, 'WEB_ADMIN_REQUIRED_MODULES', ()))
    if receipts is None:
        receipts = RestartReceipts(digest(str(store.path).encode()))
    boot = bot.server_app.extensions['hoshino_admin_boot']
    pending = False
    active_streams = set()
    receipt_timer = None

    def expire_receipts():
        nonlocal receipt_timer
        if receipt_timer is not None:
            receipt_timer.cancel()
            receipt_timer = None
        try:
            delay = receipts.prune()
        except OSError:
            return
        if delay is not None:
            receipt_timer = asyncio.get_running_loop().call_later(max(delay, 0.1), expire_receipts)

    @bot.server_app.before_serving
    async def cleanup_receipts():
        expire_receipts()

    @bot.server_app.after_serving
    async def cancel_receipt_timer():
        if receipt_timer is not None:
            receipt_timer.cancel()

    async def authorize(user, _):
        return next(iter(connected()), None) if is_superuser(user) else None

    panel = Panel('instance', '/admin', bot, policy, 900, authorize,
                  lambda _: '/admin', superuser=True)
    routes = panel.routes

    @routes.get('')
    @routes.get('/')
    async def page():
        _, session = panel.current(required=False)
        return await panel.html(logged_in=bool(session), restart_supported=restart.enabled)

    @routes.get('/api/modules')
    async def modules():
        panel.current(touch=True)
        info = await config_operation(store.info)
        return module_response(info)

    def module_response(info):
        info.update(active=sorted(boot.active), startup=boot.entries,
                    restart_supported=restart.enabled, pending=info['pending_version'] != boot.version)
        return jsonify(info)

    @routes.post('/api/modules')
    async def edit():
        panel.current(touch=True, csrf=True)
        body = await json_body()
        changes = body.get('changes')
        if not isinstance(changes, dict):
            abort(400, '修改内容无效。')
        info = await config_operation(store.edit, body.get('version'), body.get('name'), changes)
        return module_response(info)

    @routes.post('/api/modules/organize/preview')
    async def preview():
        panel.current(touch=True, csrf=True)
        return jsonify(await config_operation(store.preview))

    @routes.post('/api/modules/organize')
    async def organize():
        panel.current(touch=True, csrf=True)
        body = await json_body()
        await config_operation(store.apply, body.get('version'), body.get('inventory'))
        return jsonify(ok=True)

    @routes.post('/api/restart')
    async def start_restart():
        nonlocal pending
        panel.current(touch=True, csrf=True)
        if not restart.enabled:
            abort(409, '当前进程未由支持重启的启动脚本托管。')
        if pending or restart.requested:
            abort(409, '已有重启请求。')
        try:
            raw = store.path.read_bytes()
            try:
                expected_modules = ModuleConfig(raw).version
            except ConfigError:
                expected_modules = None
            token = receipts.issue(boot.id, digest(raw), expected_modules, admin_origin())
        except OSError:
            abort(503, '无法保存重启回执。')
        pending = True
        expire_receipts()
        response = jsonify(restarting=True, expires_in=RECEIPT_TTL)
        response.status_code = 202
        set_cookie(response, RECEIPT_COOKIE, token, STATUS_PATH, age=RECEIPT_TTL)
        # Allow the small HTTP acknowledgement to be written before draining Quart.
        asyncio.get_running_loop().call_later(0.5, restart.request_restart)
        return response

    @routes.get('/api/restart/status')
    async def restart_status():
        ticket = receipts.read(read_cookie(RECEIPT_COOKIE), admin_origin())
        if ticket is None:
            abort(404, '重启回执已失效。')
        if not boot.ready or boot.id == ticket['previous']:
            return jsonify(state='restarting')
        if (boot.config_version != ticket['expected']
                or (ticket['modules'] is not None and boot.version != ticket['modules'])):
            return jsonify(state='configuration_mismatch')
        return jsonify(state='plugins_failed' if boot.failed else 'complete',
                       failed_count=len(boot.failed), qq_connected=bool(connected()))

    @routes.get('/api/logs')
    async def logs():
        session_key, _ = panel.current()
        cursor = request.headers.get('Last-Event-ID') or request.args.get('after', '')
        if len(cursor) > 80:
            abort(400, '日志位置无效。')
        if session_key in active_streams or len(active_streams) >= 20:
            abort(429, '已有日志流，请关闭其他日志页面。')

        async def events():
            nonlocal cursor
            if session_key in active_streams or len(active_streams) >= 20:
                yield 'event: log-error\ndata: {}\n\n'
                return
            active_streams.add(session_key)
            try:
                while not restart.requested:
                    if not panel.auth.by_key(session_key, superuser=True):
                        yield 'event: signed-out\ndata: {}\n\n'
                        return
                    try:
                        batch = await asyncio.to_thread(read_logs, log.RUNTIME_PATH, cursor)
                    except OSError:
                        yield 'event: log-error\ndata: {}\n\n'
                        return
                    if batch:
                        cursor, message, reset = batch
                        if not panel.auth.by_key(session_key, superuser=True):
                            yield 'event: signed-out\ndata: {}\n\n'
                            return
                        data = json.dumps({'text': message, 'reset': reset}, ensure_ascii=False)
                        yield f'id: {cursor}\ndata: {data}\n\n'
                    else:
                        yield ': heartbeat\n\n'
                        await asyncio.sleep(1)
            finally:
                active_streams.discard(session_key)

        response = Response(events(), content_type='text/event-stream')
        response.timeout = None
        response.headers['X-Accel-Buffering'] = 'no'
        return response

    bot.server_app.register_blueprint(routes)
