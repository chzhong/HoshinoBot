import ast
import importlib.util
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from dataclasses import dataclass
from functools import wraps
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch


PLUGIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN))

from core.catalog import Profile, quote_identifier as quote, read_catalog
from core.icons import IconDownloader, asset_name, ensure_placeholder, icon_name, install_icon_compat, valid_png
from core.official import (
    CATEGORY, DEFAULT_APP_VERSION, DEFAULT_CDN, MAINTENANCE_HEADERS, MASTER, ROOT_MANIFEST,
    MaintenanceError, OfficialAssets, Release, parse_release,
)
from core.service import AutopcrFiles, RosterService


VERSION = 202611251200


def master_fixture(path, *, hashed=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.loads((PLUGIN / "core/schema.json").read_text(encoding="utf-8")) if hashed else {}
    tables = [
        ("unit_data", ("unit_id", "unit_name"), [(100101, "官服名"), (100201, "新角色"), (900001, "NPC")]),
        ("unlock_unit_condition", ("unit_id",), [(100101,), (100201,)]),
        ("unit_profile", Profile._fields, [Profile(100201, "新角色", "1", "2", "公会", "15", "150", "45",
                                                    "A", "人族", "阅读", "声优")]),
    ]
    db = sqlite3.connect(path)
    try:
        for name, fields, rows in tables:
            aliases = encoded.get(name, {})
            table = quote(aliases.get("table", name))
            columns = ",".join(quote(aliases.get(field, field)) for field in fields)
            db.execute(f"CREATE TABLE {table} ({columns})")
            db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' for _ in fields)})", rows)
        db.commit()
    finally:
        db.close()


class FilesTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.autopcr = AutopcrFiles(self.root / "autopcr", self.root / "cache")
        self.assets = SimpleNamespace(current=AsyncMock(return_value=Release(VERSION)),
                                      catalog=AsyncMock(), cached_release=Release)
        self.destination = self.root / "live"
        self.destination.mkdir()
        self.names = self.destination / "CHARA_NAME.json"
        self.names.write_text('{"1001":["我的名字","自用别名"]}', encoding="utf-8")
        self.profiles = self.destination / "CHARA_PROFILE.json"
        self.profiles.write_text('{"1001":{"名字":"自定义档案","手工字段":"保留"}}', encoding="utf-8")
        self.service = RosterService(self.destination, self.root / "state", self.autopcr, self.assets)

    def test_profile_seed_is_used_only_when_generated_file_is_missing(self):
        from core.catalog import load_files

        seed = self.destination / "profile_seed.json"
        seed.write_text('{"1001":{"名字":"默认档案"}}', encoding="utf-8")
        self.assertEqual(load_files(self.destination).profiles[1001]["名字"], "自定义档案")
        self.profiles.unlink()
        self.assertEqual(load_files(self.destination).profiles[1001]["名字"], "默认档案")

    def add_static(self):
        source = self.autopcr.root / "autopcr/util/pcr_data.py"
        source.parent.mkdir(parents=True)
        source.write_text('CHARA_NAME = {1001: ["已有角色"], 1002: ["旧静态名"]}\n'
                          'CHARA_NICKNAME = {1001: "花名"}\n'
                          'CHARA_PROFILE = {1002: {"名字": "新角色", "额外字段": "保留"}}\n'
                          'raise RuntimeError("must not execute autopcr code")\n', encoding="utf-8")

    async def test_autopcr_first_and_no_rewrite_on_repeat(self):
        self.add_static()
        master_fixture(self.autopcr.cache / "db" / f"{VERSION}.db")
        _, data, changed = await self.service.sync()
        self.assertTrue(changed)
        self.assertEqual(data.names[1001], ["我的名字", "自用别名", "官服名", "已有角色", "花名"])
        self.assertEqual(data.names[1002][0], "新角色")
        self.assertEqual(data.profiles[1001]["手工字段"], "保留")
        self.assertEqual(data.profiles[1002]["生日"], "1月2日")
        self.assertNotIn(9000, data.names)
        before = self.names.stat().st_mtime_ns, self.profiles.stat().st_mtime_ns
        _, _, changed = await self.service.sync()
        self.assertFalse(changed)
        self.assertEqual(before, (self.names.stat().st_mtime_ns, self.profiles.stat().st_mtime_ns))
        self.assets.catalog.assert_not_awaited()

    async def test_autopcr_absent_or_stale_uses_official_and_reads_hashed_fields(self):
        official = self.root / "official.db"
        master_fixture(official, hashed=True)
        self.assets.catalog.return_value = read_catalog(official, VERSION, "官服")
        self.assertEqual((await self.service.select()).data.source, "官服")
        master_fixture(self.autopcr.cache / "db" / f"{VERSION - 1}.db")
        selected, data, _ = await self.service.sync()
        self.assertEqual(selected.data.source, "官服")
        self.assertEqual(data.profiles[1002]["声优"], "声优")

    async def test_offline_prefers_existing_autopcr_cache(self):
        master_fixture(self.autopcr.cache / "db" / f"{VERSION - 1}.db")
        self.assets.current.side_effect = TimeoutError
        selected = await self.service.select()
        self.assertEqual(selected.data.version, VERSION - 1)
        self.assertIn("无法确认官服版本", selected.note)

    async def test_maintenance_error_reports_code_and_selected_cache(self):
        version = 202612301946
        master_fixture(self.autopcr.cache / "db" / f"{version}.db")
        raw = {
            "data_headers": {"result_code": 107},
            "data": {"server_error": {"status": 3, "message": "不写入日志的原始内容"}},
        }
        request = Mock(return_value=json.dumps(raw).encode())
        self.service.assets = OfficialAssets(self.root / "state", request=request)
        selected = await self.service.select()
        self.assertEqual(selected.data.version, version)
        self.assertIsNone(selected.official_version)
        self.assertIn("错误码 107，状态 3", selected.note)
        self.assertIn(f"使用本地 autopcr 主数据库（资源版本 {version}）", selected.note)
        self.assertNotIn(raw["data"]["server_error"]["message"], selected.note)
        request.assert_called_once()

    async def test_uses_autopcr_client_version_without_confusing_resource_versions(self):
        self.autopcr.cache.mkdir()
        (self.autopcr.cache / "version.txt").write_text("13.2.1\n", encoding="utf-8")
        master_fixture(self.autopcr.cache / "db" / f"{VERSION + 1}.db")
        (self.autopcr.cache / "db" / f"{VERSION + 2}.db").write_bytes(b"incomplete download")
        request = Mock(return_value=json.dumps({"data": {"manifest_ver": str(VERSION)}}).encode())
        self.service.assets = OfficialAssets(self.root / "state", request=request)

        selected = await self.service.select()

        self.assertEqual(selected.client_version, "13.2.1")
        self.assertEqual(selected.official_version, VERSION)
        self.assertEqual(selected.data.version, VERSION + 1)
        self.assertEqual(request.call_args.kwargs["headers"]["APP-VER"], "13.2.1")
        self.assertEqual(request.call_args.kwargs["headers"]["RES-VER"], MAINTENANCE_HEADERS["RES-VER"])
        self.assertEqual(MAINTENANCE_HEADERS["APP-VER"], DEFAULT_APP_VERSION)

    def test_stale_or_invalid_autopcr_client_version(self):
        self.autopcr.cache.mkdir()
        version_file = self.autopcr.cache / "version.txt"
        version_file.write_text("11.7.2", encoding="utf-8")
        self.assertEqual(self.autopcr.client_version(), DEFAULT_APP_VERSION)
        constants = self.autopcr.root / "autopcr/constants.py"
        constants.parent.mkdir(parents=True)
        constants.write_text('DEFAULT_APP_VERSION = "13.2.0"\nraise RuntimeError("never import")\n',
                             encoding="utf-8")
        self.assertEqual(self.autopcr.client_version(), "13.2.0")
        version_file.write_text("13.2.1\ninvalid", encoding="utf-8")
        self.assertEqual(self.autopcr.client_version(), "13.2.0")

    def test_maintenance_errors_distinguish_json_and_missing_version(self):
        for payload, error in (
            (b"<html>", "不是有效 JSON"),
            (b'{"data":{}}', "未返回有效资源版本"),
            (b'{"data":{"required_manifest_ver":"202612301934"}}', "manifest_ver"),
        ):
            with self.subTest(payload=payload), self.assertRaisesRegex(MaintenanceError, error):
                parse_release(payload)

    async def test_new_database_is_selected_even_if_cache_meets_session_version(self):
        session_version, cached_version, latest = 202612301934, 202612301946, 202612302145
        master_fixture(self.autopcr.cache / "db" / f"{cached_version}.db")
        official = self.root / "official.db"
        master_fixture(official)
        request = Mock(return_value=json.dumps({"data": {
            "manifest_ver": str(latest), "required_manifest_ver": str(session_version),
        }}).encode())
        assets = OfficialAssets(self.root / "state", request=request)
        self.service.assets = assets
        assets.catalog = AsyncMock(return_value=read_catalog(official, latest, "官服主数据库"))

        selected = await self.service.select()

        self.assertEqual(selected.official_version, latest)
        self.assertEqual(selected.data.version, latest)
        assets.catalog.assert_awaited_once_with(Release(latest))

    async def test_official_failure_leaves_existing_files(self):
        before = self.names.read_bytes(), self.profiles.read_bytes()
        self.assets.catalog.side_effect = TimeoutError
        with self.assertRaises(RuntimeError):
            await self.service.sync()
        self.assertEqual(before, (self.names.read_bytes(), self.profiles.read_bytes()))

    async def test_write_failure_restores_first_file(self):
        master_fixture(self.autopcr.cache / "db" / f"{VERSION}.db")
        before = self.names.read_bytes(), self.profiles.read_bytes()
        real_replace = os.replace

        def replace(src, dst):
            if dst == self.profiles:
                raise PermissionError
            real_replace(src, dst)

        with patch("core.catalog.os.replace", side_effect=replace), self.assertRaises(PermissionError):
            await self.service.sync()
        self.assertEqual(before, (self.names.read_bytes(), self.profiles.read_bytes()))

    async def test_official_manifest_fixture_and_cache(self):
        release = Release(VERSION)
        prefix = f"{DEFAULT_CDN}/Manifest/{CATEGORY}/{VERSION}/"
        child = "manifest/masterdata_assetmanifest"
        digest = "a" * 32
        pool_digest = "b" * 16
        raw = json.dumps({"data": {"manifest_ver": str(VERSION),
                                   "resource": ["example.com/client_ob_771/"]}}).encode()
        self.assertEqual(parse_release(raw), release)
        request = Mock(side_effect=lambda url, **_: {
            prefix + ROOT_MANIFEST: (f"{child},{digest},every,123\n{child}_s,{digest},every,123\n"
                                     f"manifest/unused_assetmanifest,{digest},every,1\n").encode(),
            prefix + child: f"{MASTER},{digest},every,123\n{asset_name(1002, 3)},{digest},every,123\n".encode(),
            prefix + child + "_s": f"{MASTER},{pool_digest},tutorial2,123,\n".encode(),
        }[url])
        cache = self.root / "state"
        manifest = await OfficialAssets(cache, request).manifest(release)
        self.assertEqual(set(manifest), {MASTER, asset_name(1002, 3)})
        self.assertEqual(manifest[MASTER], pool_digest)
        request.reset_mock()
        self.assertEqual(await OfficialAssets(cache, request).manifest(release), manifest)
        request.assert_not_called()


@unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow required for PNG tests")
class IconsTest(unittest.IsolatedAsyncioTestCase):
    async def test_download_reuse_corrupt_png_retry_and_web_object(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target, cache = root / "res", root / "autopcr"
            target.mkdir()
            (cache / "image").mkdir(parents=True)
            valid = target / icon_name(1001, 3)
            Image.new("RGB", (3, 3), (1, 2, 3)).save(valid)
            original = valid.read_bytes()
            (target / icon_name(1001, 6)).write_bytes(b"broken")
            Image.new("RGB", (3, 3)).save(cache / "image/unit_icon_unit_100111.png")
            asset = asset_name(1001, 6)
            assets = SimpleNamespace(manifest=AsyncMock(return_value={asset: "hash"}), bundle=AsyncMock())
            downloader = IconDownloader(target, cache, assets)
            with patch("core.icons.decode_bundle", side_effect=ValueError):
                counts, _, _ = await downloader.download({1001}, Release(VERSION))
            self.assertEqual((counts["已存在"], counts["已下载"], counts["失败"]), (1, 1, 1))
            self.assertEqual(valid.read_bytes(), original)
            assets.manifest.return_value = {}
            counts, _, _ = await downloader.download({1001}, Release(VERSION))
            self.assertEqual((counts["已存在"], counts["无对应资源"]), (2, 1))

            @dataclass
            class Chara:
                id: int
                star: int = 3
                icon = "old interface"

            resource = SimpleNamespace(img=lambda _, name: SimpleNamespace(path=str(target / name)))
            self.assertTrue(install_icon_compat(SimpleNamespace(Chara=Chara), resource))
            self.assertFalse(install_icon_compat(SimpleNamespace(Chara=Chara), resource))
            self.assertEqual((await Chara(1001).get_icon(6)).path, str(valid))
            self.assertEqual(Chara(1001).icon, "old interface")
            self.assertTrue(valid_png(Path((await Chara(9999).get_icon(3)).path)))


class RuntimeTest(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(importlib.util.find_spec("nonebot"), "NoneBot 1.x required for plugin discovery")
    def test_nonebot_discovers_plugin_entry(self):
        from nonebot.plugin import load_plugins

        module = "hoshino.modules.pcr_roster.entry"
        discovered = object()
        with patch("nonebot.plugin.load_plugin", return_value=discovered) as load:
            self.assertEqual(load_plugins(str(PLUGIN), "hoshino.modules.pcr_roster"), {discovered})
            load.assert_called_once_with(module)

    async def test_runtime_refresh_and_superuser_commands(self):
        package = ModuleType("_roster_entrypoint_test")
        package.__path__ = [str(PLUGIN)]
        name = f"{package.__name__}.entry"
        spec = importlib.util.spec_from_file_location(name, PLUGIN / "entry.py")
        plugin = importlib.util.module_from_spec(spec)
        chara = ModuleType("hoshino.modules.priconne.chara")
        chara.Chara = type("Chara", (), {})
        chara.roster = SimpleNamespace(_roster={})
        data = ModuleType("hoshino.modules.priconne._pcr_data")
        names = data.CHARA_NAME = {1001: ["旧角色"]}
        profiles = data.CHARA_PROFILE = {}
        decorator = lambda *args, **kw: (lambda f: f)
        commands = {}

        def on_command(name, **options):
            def register(handler):
                commands[name] = handler, options
                return handler
            return register

        hoshino = ModuleType("hoshino")
        hoshino.Service = lambda *args, **kw: SimpleNamespace(logger=Mock(), scheduled_job=decorator)
        hoshino.R = SimpleNamespace()
        hoshino.util = SimpleNamespace(normalize_str=str.lower)
        hoshino.priv = SimpleNamespace(SUPERUSER=999)
        hoshino.config = SimpleNamespace(SUPERUSERS={1})
        nonebot = ModuleType("nonebot")
        nonebot.on_startup = lambda f: f
        nonebot.on_command = on_command
        service = ModuleType("hoshino.service")
        source = PLUGIN.parents[1] / "service.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        sucmd = next(node for node in tree.body if getattr(node, "name", None) == "sucmd")
        exec(compile(ast.Module(body=[sucmd], type_ignores=[]), str(source), "exec"),
             dict(wraps=wraps, hoshino=hoshino, nonebot=nonebot, CommandSession=object, Callable=object,
                  _PauseException=RuntimeError, _FinishException=RuntimeError, SwitchException=RuntimeError,
                  sulogger=Mock()), service.__dict__)
        with patch.dict(sys.modules, {name: plugin, package.__name__: package, "hoshino": hoshino, "nonebot": nonebot,
                                      chara.__name__: chara, data.__name__: data, service.__name__: service}):
            spec.loader.exec_module(plugin)
            report = plugin.describe({"version": VERSION, "client_version": "13.2.1", "official_version": None})
            self.assertIn(f"资源版本：{VERSION}", report)
            self.assertIn("查询用客户端版本：13.2.1，官服资源版本：未确认", report)
            plugin.refresh_runtime(SimpleNamespace(names={1002: ["NEW"]}, profiles={1002: {"名字": "NEW"}}))
            self.assertIs(names, data.CHARA_NAME)
            self.assertIs(profiles, data.CHARA_PROFILE)
            self.assertEqual(chara.roster._roster["new"], 1002)
            self.assertEqual(names, {1002: ["NEW"]})
            self.assertEqual({key: options["aliases"] for key, (_, options) in commands.items()}, {
                "pcr-roster-status": ("花名册状态",), "pcr-roster-sync": ("同步花名册",),
                "pcr-roster-download-icons": ("下载所有角色头像",),
            })
            event = SimpleNamespace(user_id=2, detail_type="private", message_id=42)
            session = SimpleNamespace(bot=object(), send=AsyncMock(), event=event, current_arg="")
            plugin.sync_once = AsyncMock(return_value="同步成功")
            plugin.download_job = AsyncMock()
            plugin.read_status = Mock(return_value={})
            for handler, options in commands.values():
                self.assertTrue(options["privileged"])
                self.assertFalse(options["only_to_me"])
                await handler(session)
            session.send.assert_not_awaited()
            plugin.sync_once.assert_not_awaited()
            plugin.download_job.assert_not_awaited()

            event.user_id = 1
            await commands["pcr-roster-status"][0](session)
            session.send.assert_awaited_once_with("花名册：暂无成功同步记录。")
            event.detail_type = "group"
            await commands["pcr-roster-sync"][0](session)
            session.send.assert_awaited_with("同步成功")

            session.current_arg = "额外参数"
            await commands["pcr-roster-download-icons"][0](session)
            plugin.download_job.assert_not_awaited()
            session.current_arg = ""
            event.detail_type = "private"
            await commands["pcr-roster-download-icons"][0](session)
            await plugin.icon_job
            plugin.download_job.assert_awaited_once_with(session.bot, session.event)
