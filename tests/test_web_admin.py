"""Offline tests for configuration writes and the two Quart management panels."""

import asyncio
import hashlib
import logging
from pathlib import Path
import re
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from quart import Blueprint, Quart


# Exercise the real HTTP handlers without importing local Hoshino config or plugins.
root = Path(__file__).resolve().parents[1]
framework = ModuleType('hoshino')
framework.__path__ = [str(root / 'hoshino')]
framework.config = SimpleNamespace(SUPERUSERS=[100], DEBUG=False)
framework.get_self_ids = lambda: (900,)
framework.logger = logging.getLogger('test.web_admin')
framework.log = SimpleNamespace(RUNTIME_PATH=Path('unused.log'))
framework.priv = SimpleNamespace(ADMIN=21, OWNER=22, SUPERUSER=999, check_block_user=lambda _: False)
framework.restart = SimpleNamespace(enabled=True, requested=False, request_restart=Mock())
framework.Service = SimpleNamespace(get_loaded_services=lambda: {})


def setUpModule():
    global auth, groups, instance, module_config, operations, Boot
    patcher = patch.dict('sys.modules', {'hoshino': framework})
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)
    from hoshino.web_admin import auth, groups, instance, module_config, operations
    from hoshino.web_admin.boot import Boot


HOST = 'bot.example.test'
ORIGIN = 'https://' + HOST
HTTP_HOST = HOST + ':8080'
HTTP_ORIGIN = 'http://' + HTTP_HOST
CONFIG = (b"DEBUG = False\r\n"
          b"MODULES_ON = {\r\n"
          b"    'pages',\r\n"
          b"    'missing',\r\n"
          b"    'su_admin_web',\r\n"
          b"    # 'retired',\r\n"
          b"    # unrelated comment\r\n"
          b"}  # preserve this\r\n"
          b"PORT = 8080\r\n")


class ModulesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.config = self.root / '__bot__.py'
        self.config.write_bytes(CONFIG)
        self.modules = self.root / 'modules'
        self.modules.mkdir()
        for name in ('pages', 'su_admin_web', '新目录', 'new_plugin', 'retired', 'malformed', 'broken_parent'):
            (self.modules / name).mkdir()
        for name in ('pages', 'su_admin_web', 'new_plugin'):
            # Discovery must not import entries.
            (self.modules / name / 'entry.py').write_text('raise RuntimeError("only syntax")\n')
        (self.modules / 'retired' / '_private.py').touch()
        (self.modules / 'malformed' / 'oops.py').write_text('not syntax!\n')
        (self.modules / 'broken_parent' / '__init__.py').write_text('not syntax!\n')
        (self.modules / 'broken_parent' / 'entry.py').touch()
        self.store = module_config.ModuleStore(self.config, self.modules)

    def test_preview_apply_name_and_pending_version(self):
        preview = self.store.preview()
        self.assertEqual(preview['removed_enabled'], ['missing'])
        self.assertEqual(preview['added_disabled'], ['new_plugin'])
        self.assertEqual(self.config.read_bytes(), CONFIG)
        self.store.apply(preview['version'], preview['inventory'])
        content = self.config.read_bytes()
        self.assertIn(b"    # 'new_plugin',", content)
        self.assertNotIn(b'malformed', content)
        self.assertNotIn(b'retired', content)
        self.assertTrue(content.startswith(b'DEBUG = False\r\n'))
        self.assertTrue(content.endswith(b'}  # preserve this\r\nPORT = 8080\r\n'))
        self.assertEqual('', self.store.preview()['diff'])
        original_version = self.store.source().version
        self.store.edit(self.store.source().revision, 'new_plugin', {'label': '示例插件'})
        self.assertIn('# 名称: 示例插件', self.config.read_text('utf-8'))
        self.assertEqual(original_version, self.store.source().version)
        self.store.edit(self.store.source().revision, 'new_plugin', {'enabled': True})
        self.assertIn('new_plugin', self.store.source().active)
        self.assertNotEqual(original_version, self.store.source().version)
        with self.assertRaises(module_config.ConfigError):
            self.store.edit(self.store.source().revision, 'pages', {'enabled': False})

    def test_stale_inventory_revision_and_order(self):
        preview = self.store.preview()
        (self.modules / 'new_plugin' / 'entry.py').unlink()
        with self.assertRaises(module_config.StaleConfig):
            self.store.apply(preview['version'], preview['inventory'])
        preview = self.store.preview()
        self.config.write_bytes(b"MODULES_ON = ['su_admin_web', 'pages']\n")
        with self.assertRaises(module_config.StaleConfig):
            self.store.apply(preview['version'], preview['inventory'])
        preview = self.store.preview()
        self.assertTrue(preview['order_conflicts'])
        with self.assertRaises(module_config.ConfigError):
            self.store.apply(preview['version'], preview['inventory'])

    def test_do_not_rewrite_dynamic_configuration(self):
        for text in (b"MODULES_ON = get_modules()", b"MODULES_ON = ['x']; MODULES_ON.append('y')",
                     b"MODULES_ON = ['x']\nif condition:\n    MODULES_ON = []\n"):
            with self.subTest(text=text), self.assertRaises(module_config.ConfigError):
                module_config.ModuleConfig(text)

    def test_legacy_labels_invalid_reasons_and_required_modules(self):
        for name in ('pcr-rank', 'groupmanager'):
            (self.modules / name).mkdir()
            (self.modules / name / 'entry.py').touch()
        legacy = ("MODULES_ON = {\n"
                  "    'pages',#网页端\n"
                  "    'su_admin_web',  # 名称：实例管理\n"
                  "    'groupmanager',#群管插件\n"
                  "    #'pcr-rank',#自动更新rank\n"
                  "    #'gone',#目录不存在\n"
                  "    #'retired',\n"
                  "}\n").encode()
        self.config.write_bytes(legacy)
        self.store = module_config.ModuleStore(self.config, self.modules, required=['groupmanager'])
        info = self.store.info()
        entries = {item['name']: item for item in info['modules']}
        self.assertEqual(entries['pcr-rank']['label'], '自动更新rank')
        self.assertTrue(entries['pcr-rank']['valid'])
        self.assertFalse(entries['pcr-rank']['enabled'])
        self.assertEqual(entries['pages']['label'], '网页端')
        self.assertEqual(entries['su_admin_web']['label'], '实例管理')
        self.assertTrue(entries['groupmanager']['protected'])
        self.assertTrue(entries['retired']['directory_exists'])
        self.assertFalse(entries['retired']['valid'])
        self.assertFalse(entries['gone']['directory_exists'])
        for mod in ('pages', 'groupmanager'):
            with self.assertRaises(module_config.ConfigError):
                self.store.edit(info['version'], mod, {'enabled': False})
        for mod in ('retired', 'gone'):
            with self.assertRaises(module_config.ConfigError):
                self.store.edit(info['version'], mod, {'enabled': True})
        new_info = self.store.edit(info['version'], 'pcr-rank', {'label': '自动更新 Rank'})
        self.assertNotEqual(info['version'], new_info['version'])
        self.assertEqual(info['pending_version'], new_info['pending_version'])
        self.assertIn("# 'pcr-rank',  # 名称: 自动更新 Rank", self.config.read_text('utf-8'))
        self.assertNotIn('#自动更新rank', self.config.read_text('utf-8'))
        preview = self.store.preview()
        self.store.apply(preview['version'], preview['inventory'])
        self.assertIn('群管插件', self.config.read_text('utf-8'))
        self.assertNotIn('gone', self.config.read_text('utf-8'))


class FakeBot:
    def __init__(self):
        self.server_app = Quart(__name__, static_folder=None)
        self.server_app.register_blueprint(
            Blueprint('pages', __name__, static_folder='static', static_url_path='/web/assets'))
        self.server_app.config['TESTING'] = True
        self.sms = []
        self.roles = {20: {200: 'admin', 201: 'member'}, 30: {200: 'member'}}
        self.member_calls = []
        self.group_list_calls = 0

    async def send_private_msg(self, *, self_id, user_id, message):
        code = re.search(r'[0-9]{8}', message)[0]
        self.sms.append((user_id, code))

    async def get_group_list(self, **_):
        self.group_list_calls += 1
        return [{'group_id': gid, 'group_name': str(gid)} for gid in self.roles]

    async def get_group_member_info(self, *, group_id, user_id, **_):
        self.member_calls.append(group_id)
        return {'group_id': group_id, 'user_id': user_id, 'role': self.roles.get(group_id, {}).get(user_id)}


class FakeService:
    visible = False

    def __init__(self, name, level):
        self.name = name
        self.manage_priv = level
        self.enabled = set()

    def check_enabled(self, gid):
        return gid in self.enabled

    def set_enable(self, gid):
        self.enabled.add(gid)

    def set_disable(self, gid):
        self.enabled.discard(gid)


class PanelsTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name)
        config = self.path / '__bot__.py'
        config.write_text("MODULES_ON = {'pages', 'group_admin_web', 'su_admin_web'}\n")
        self.store = module_config.ModuleStore(config, self.path)
        for name in ('pages', 'group_admin_web', 'su_admin_web'):
            (self.path / name).mkdir()
            (self.path / name / 'entry.py').touch()
        self.receipts = operations.RestartReceipts('test', root=self.path)
        self.service = FakeService('hidden', 21)
        self.protected = FakeService('protected', 999)
        for patcher in (
            patch.object(framework.Service, 'get_loaded_services',
                         lambda: {item.name: item for item in (self.service, self.protected)}),
            patch.object(framework.restart, 'request_restart', Mock()),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.bot, self.client = self.application()

    def application(self, *, failures=False, origins=ORIGIN, proxies=()):
        bot = FakeBot()
        boot = Boot(set(self.store.source().active), self.store.path)
        boot.ready = True
        if failures:
            boot.missing('broken_module')
        bot.server_app.extensions['hoshino_admin_boot'] = boot
        policy = auth.WebPolicy(origins, proxies)
        groups.register(bot, policy)
        instance.register(bot, policy, store=self.store, receipts=self.receipts)
        return bot, bot.server_app.test_client()

    async def req(self, path, *, body=None, csrf='', client=None, scheme='https', origin=ORIGIN,
                  host=HOST, forwarded=None, peer=None):
        client = client or self.client
        headers = {'Host': host, 'Origin': origin, 'X-CSRF-Token': csrf}
        if forwarded:
            headers['X-Forwarded-Proto'] = forwarded
        scope = {'client': (peer, 0)} if peer else None
        if body is None:
            return await client.get(path, scheme=scheme, headers=headers, scope_base=scope)
        return await client.post(path, scheme=scheme, headers=headers, scope_base=scope, json=body)

    async def login(self, base, user, gid=None):
        data = {'qq': str(user)}
        if gid is not None:
            data['gid'] = str(gid)
        response = await self.req(base + '/api/login/code', body=data)
        self.assertEqual(response.status_code, 200, await response.get_data(as_text=True))
        self.assertEqual(self.bot.sms[-1][0], user)
        code = self.bot.sms[-1][1]
        response = await self.req(base + '/api/login/verify', body={'code': code})
        self.assertEqual(response.status_code, 200, await response.get_data(as_text=True))
        return code, (await (await self.req(base + '/api/session')).get_json())['csrf'], await response.get_json()

    async def test_group_permissions_hidden_and_scope(self):
        denied = await self.req('/group_admin/api/login/code', body={'qq': '201', 'gid': '20'})
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(self.bot.sms, [])
        _, token, payload = await self.login('/group_admin', 200, 20)
        self.assertEqual(payload['next'], '/group_admin/20')
        _, other = self.application()
        login = await self.req('/group_admin/20', client=other)
        self.assertEqual(login.status_code, 200)
        html = await login.get_data(as_text=True)
        self.assertNotIn('超管可填', html)
        self.assertIn('list="known-groups"', html)
        self.assertEqual((await self.req('/admin/api/modules')).status_code, 401)
        page = await self.req('/group_admin/20')
        self.assertIn('服务开关', await page.get_data(as_text=True))
        listing = await (await self.req('/group_admin/api/20/services')).get_json()
        self.assertTrue(all(row['hidden'] for row in listing['services']))
        path = '/group_admin/api/20/services'
        self.assertEqual((await self.req(path, body={'name': 'protected', 'enabled': True}, csrf=token)).status_code, 403)
        self.assertEqual((await self.req(path, body={'name': 'hidden', 'enabled': True})).status_code, 403)
        self.assertEqual((await self.req(path, body={'name': 'hidden', 'enabled': True}, csrf=token)).status_code, 200)
        self.assertEqual(self.service.enabled, {20})
        self.assertEqual((await self.req('/group_admin/api/30/services')).status_code, 403)
        self.bot.roles[20][200] = 'member'
        self.assertEqual((await self.req(path, body={'name': 'hidden', 'enabled': False}, csrf=token)).status_code, 403)
        self.assertEqual(self.service.enabled, {20})

    async def test_superuser_alias_and_bounded_group_discovery(self):
        _, _, payload = await self.login('/group_admin', 100, '*')
        self.assertEqual(payload['next'], '/group_admin/all')
        self.assertEqual((await self.req('/group_admin/su')).status_code, 302)
        self.assertEqual((await self.req('/group_admin/api/30/services')).status_code, 200)
        _, token, _ = await self.login('/group_admin', 200, 20)
        self.assertTrue(token)
        data = await (await self.req('/group_admin/api/groups')).get_json()
        self.assertEqual([row['id'] for row in data['groups']], ['20'])
        calls = self.bot.group_list_calls
        refresh = await self.req('/group_admin/api/groups?refresh=1')
        self.assertEqual(refresh.status_code, 200)
        self.assertEqual(self.bot.group_list_calls, calls + 1)
        directory = groups.Groups(self.bot)
        self.bot.roles.update({gid: {} for gid in range(500, 515)})
        self.bot.member_calls.clear()
        self.assertEqual(await directory.choices(200), {'manual': True, 'groups': []})
        self.assertEqual(self.bot.member_calls, [])

    async def test_otp_replay_origin_idle_and_revocation(self):
        self.assertEqual((await self.req('/admin', scheme='http')).status_code, 403)
        self.assertEqual((await self.req('/admin/api/login/code', body={'qq': '100'},
                                         origin='https://other.test')).status_code, 403)
        code, csrf, _ = await self.login('/admin', 100)
        self.assertEqual((await self.req('/admin/api/login/verify', body={'code': code})).status_code, 401)
        self.assertEqual((await self.req('/admin/api/login/code', body={'qq': '100'})).status_code, 429)
        self.assertEqual((await self.req('/admin/api/modules')).status_code, 200)
        self.assertEqual((await self.req('/admin/api/modules/organize/preview', body={}, csrf=csrf)).status_code, 200)
        now = auth.time.monotonic()
        with patch.object(auth, 'time', SimpleNamespace(monotonic=lambda: now + 899)):
            self.assertEqual((await self.req('/admin/api/session')).status_code, 200)
        with patch.object(auth, 'time', SimpleNamespace(monotonic=lambda: now + 901)):
            self.assertEqual((await self.req('/admin/api/session')).status_code, 401)

    async def test_otp_expiry_and_browser_binding(self):
        response = await self.req('/admin/api/login/code', body={'qq': '100'})
        self.assertEqual(response.status_code, 200)
        code = self.bot.sms[-1][1]
        other = self.bot.server_app.test_client()
        self.assertEqual((await self.req('/admin/api/login/verify', body={'code': code}, client=other)).status_code, 401)
        now = auth.time.monotonic()
        with patch.object(auth, 'time', SimpleNamespace(monotonic=lambda: now + 301)):
            response = await self.req('/admin/api/login/verify', body={'code': code})
            self.assertEqual(response.status_code, 401)

    async def test_http_and_https_origins_are_independent(self):
        self.bot, self.client = self.application(origins=[ORIGIN, HTTP_ORIGIN])
        http = {'scheme': 'http', 'host': HTTP_HOST, 'origin': HTTP_ORIGIN}
        issued = await self.req('/admin/api/login/code', body={'qq': '100'}, **http)
        self.assertEqual(issued.status_code, 200)
        self.assertNotIn('Secure', issued.headers['Set-Cookie'])
        self.assertIn('HttpOnly', issued.headers['Set-Cookie'])
        code = self.bot.sms[-1][1]
        self.assertEqual((await self.req('/admin/api/login/verify', body={'code': code})).status_code, 401)
        response = await self.req('/admin/api/login/verify', body={'code': code}, **http)
        self.assertEqual(response.status_code, 200)
        csrf = (await (await self.req('/admin/api/session', **http)).get_json())['csrf']
        self.assertEqual((await self.req('/admin/api/session')).status_code, 401)
        self.assertEqual((await self.req('/admin', scheme='http')).status_code, 403)
        self.assertEqual((await self.req('/admin/api/logout', body={}, csrf=csrf,
                                         **dict(http, origin=ORIGIN))).status_code, 403)

        # The server also binds tokens to the origin even if cookie headers are copied manually.
        session = next(cookie for cookie in self.client.cookie_jar
                       if cookie.name.startswith('hoshino-instance-'))
        suffix = hashlib.sha256(ORIGIN.encode()).hexdigest()[:16]
        self.client.set_cookie(HOST, '__Secure-hoshino-instance-' + suffix, session.value,
                               path='/admin', secure=True)
        self.assertEqual((await self.req('/admin/api/session')).status_code, 401)

        response = await self.req('/admin/api/restart', body={}, csrf=csrf, **http)
        self.assertEqual(response.status_code, 202)
        receipt = next(cookie for cookie in self.client.cookie_jar
                       if cookie.name.startswith('hoshino-restart-receipt-'))
        self.client.set_cookie(HOST, '__Secure-hoshino-restart-receipt-' + suffix, receipt.value,
                               path='/admin/api/restart/status', secure=True)
        self.assertEqual((await self.req('/admin/api/restart/status')).status_code, 404)
        self.assertEqual((await self.req('/admin/api/restart/status', **http)).status_code, 200)

    async def test_proxy_scheme_requires_a_trusted_peer(self):
        self.bot, self.client = self.application(origins=[ORIGIN], proxies=['127.0.0.1'])
        self.assertEqual((await self.req('/admin', scheme='http', forwarded='https',
                                         peer='192.0.2.1')).status_code, 403)
        response = await self.req('/admin/api/login/code', body={'qq': '100'}, scheme='http',
                                  forwarded='https', peer='127.0.0.1')
        self.assertEqual(response.status_code, 200)
        self.assertIn('; Secure;', response.headers['Set-Cookie'])

    def test_origin_config_does_not_require_onebot_token(self):
        config = SimpleNamespace(MODULES_ON={'pages'}, WEB_ADMIN_ORIGINS=[ORIGIN, HTTP_ORIGIN],
                                 WEB_ADMIN_ORIGIN='https://ignored.example.test')
        with patch.object(auth, 'config', config):
            self.assertEqual(auth.management_policy().origins, {ORIGIN, HTTP_ORIGIN})
        del config.WEB_ADMIN_ORIGINS
        with patch.object(auth, 'config', config):
            self.assertEqual(auth.management_policy().origins, {'https://ignored.example.test'})
        for invalid in ('ftp://bot.example.test', 'http://bot.example.test/path', 'https://[::1]suffix',
                        'https://user@bot.example.test'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                auth.WebPolicy([invalid])

    async def test_log_stream_is_closed_when_user_logs_out(self):
        _, csrf, _ = await self.login('/admin', 100)
        path = self.path / 'runtime.log'
        path.write_text('第一条\n', 'utf-8')
        with patch.object(framework.log, 'RUNTIME_PATH', path):
            async with self.client.request('/admin/api/logs', scheme='https', headers={'Host': HOST}) as sse:
                first = await asyncio.wait_for(sse.receive(), timeout=3)
                self.assertIn('第一条', first.decode())
                self.assertTrue(first.startswith(b'id: '))
                self.assertEqual((await self.req('/admin/api/logout', body={}, csrf=csrf)).status_code, 200)
                message = await asyncio.wait_for(sse.receive(), timeout=3)
                if message.startswith(b':'):
                    message = await asyncio.wait_for(sse.receive(), timeout=3)
                self.assertIn(b'event: signed-out', message)

    async def test_only_restart_receipt_crosses_process_boundary(self):
        _, token, _ = await self.login('/admin', 100)
        response = await self.req('/admin/api/restart', body={}, csrf=token)
        self.assertEqual(response.status_code, 202)
        self.assertEqual((await (await self.req('/admin/api/restart/status')).get_json())['state'], 'restarting')
        self.assertEqual((await self.req('/admin/api/restart', body={}, csrf=token)).status_code, 409)
        _, restarted = self.application(failures=True)
        for cookie in self.client.cookie_jar:
            restarted.set_cookie(HOST, cookie.name, cookie.value, path=cookie.path, secure=True)
        status = await self.req('/admin/api/restart/status', client=restarted)
        self.assertEqual(await status.get_json(), {'state': 'plugins_failed', 'failed_count': 1, 'qq_connected': True})
        for path in ('session', 'modules', 'logs'):
            self.assertEqual((await self.req('/admin/api/' + path, client=restarted)).status_code, 401)
        self.assertEqual((await self.req('/admin/api/restart', body={}, csrf=token, client=restarted)).status_code, 401)
        await asyncio.sleep(0.55)
        framework.restart.request_restart.assert_called_once()


class LogsTest(unittest.TestCase):
    def test_bounded_resume_across_rotation(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'runtime.log'
            path.write_text('之前\n', encoding='utf-8')
            cursor, text, reset = operations.read_logs(path, None)
            self.assertEqual((text, reset), ('之前\n', False))
            path.rename(path.with_suffix('.log.1'))
            path.write_text('之后\n', encoding='utf-8')
            _, text, reset = operations.read_logs(path, cursor)
            self.assertEqual((text, reset), ('之后\n', False))
