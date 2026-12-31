import asyncio
import ast
import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .catalog import Catalog, load_files, merge_catalog, read_autopcr_data, read_catalog, save_files
from .official import DEFAULT_APP_VERSION, MaintenanceError, OfficialAssets, Release


APP_VERSION = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,6}){2}")


def version_parts(version):
    if isinstance(version, str) and APP_VERSION.fullmatch(version):
        return tuple(map(int, version.split(".")))
    return ()


def optional_path(env, default):
    return Path(os.environ[env]).expanduser() if os.environ.get(env) else default


@dataclass(frozen=True)
class AutopcrFiles:
    root: Path
    cache: Path

    @classmethod
    def discover(cls):
        root = optional_path("PCR_ROSTER_AUTOPCR_ROOT", Path(__file__).resolve().parents[2] / "autopcr")
        default_cache = root.parent / "cache" if (root / "util/pcr_data.py").is_file() else root / "cache"
        return cls(root, optional_path("PCR_ROSTER_AUTOPCR_CACHE", default_cache))

    def static_catalog(self):
        for path in (self.root / "autopcr/util/pcr_data.py", self.root / "util/pcr_data.py"):
            if path.is_file():
                return read_autopcr_data(path)
        return Catalog()

    def client_version(self):
        try:
            with (self.cache / "version.txt").open(encoding="utf-8") as stream:
                contents = stream.read(65)
                cached = contents.strip() if len(contents) <= 64 else ""
        except (OSError, UnicodeError):
            cached = ""

        default = ""
        for path in (self.root / "autopcr/constants.py", self.root / "constants.py"):
            try:
                tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError, SyntaxError):
                continue
            for node in reversed(tree.body):
                if isinstance(node, ast.Assign) and any(
                    isinstance(target, ast.Name) and target.id == "DEFAULT_APP_VERSION" for target in node.targets
                ):
                    if isinstance(node.value, ast.Constant):
                        default = node.value.value
                    break
            if version_parts(default):
                break
        return max((cached, default, DEFAULT_APP_VERSION), key=version_parts)


def cached_catalog(directory, pattern, prefix, source):
    candidates = [(int(version), path) for path in directory.glob(pattern)
                  if (version := path.stem.removeprefix(prefix)).isascii() and version.isdigit()]
    for version, path in sorted(candidates, reverse=True):
        try:
            return read_catalog(path, version, source)
        except (OSError, TypeError, ValueError, sqlite3.Error):
            continue
    return Catalog()


@dataclass
class Selection:
    data: Catalog
    aliases: Catalog
    release: Release | None
    note: str = ""
    client_version: str = DEFAULT_APP_VERSION
    official_version: int | None = None


class RosterService:
    def __init__(self, directory, state, autopcr=None, assets=None):
        self.directory = directory
        self.state = state
        self.autopcr = autopcr or AutopcrFiles.discover()
        self.assets = assets or OfficialAssets(state)

    async def select(self):
        def read_local():
            try:
                static = self.autopcr.static_catalog()
            except (OSError, ValueError, TypeError, SyntaxError):
                static = Catalog()
            return (self.autopcr.client_version(), static,
                    cached_catalog(self.autopcr.cache / "db", "*.db", "", "autopcr 主数据库"),
                    cached_catalog(self.state, "master-*.db", "master-", "官服主数据库缓存"))

        client_version, static, autopcr, official_cache = await asyncio.to_thread(read_local)
        release, note = None, ""
        try:
            release = await self.assets.current(client_version=client_version)
        except MaintenanceError as error:
            note = f"无法确认官服版本：{error}"
        except Exception as error:
            note = f"无法确认官服版本（{type(error).__name__}）"
        official_version = release.version if release else None

        if release and autopcr.version >= release.version:
            selected = autopcr
        elif release and official_cache.version >= release.version:
            selected = official_cache
        elif release:
            try:
                selected = await self.assets.catalog(release)
            except Exception as error:
                note = f"官服更新失败（{type(error).__name__}）"
                selected = max((autopcr, official_cache), key=lambda data: data.version)
        else:
            selected = max((autopcr, official_cache), key=lambda data: data.version)

        if not selected.names:
            if not static.names:
                raise RuntimeError(note or "没有可用的角色数据")
            reason = note or "主数据库不可用"
            return Selection(static, Catalog(), release, f"{reason}；使用 {static.source}",
                             client_version, official_version)
        if note:
            note = f"{note}；使用本地 {selected.source}（资源版本 {selected.version}）"
        if (not release or selected.version != release.version) and selected.version:
            release = self.assets.cached_release(selected.version)
        return Selection(selected, static, release, note, client_version, official_version)

    async def sync(self):
        selected = await self.select()

        def update():
            before = load_files(self.directory)
            after = merge_catalog(before, selected.data, selected.aliases)
            changed = save_files(self.directory, before, after)
            return after, changed

        after, changed = await asyncio.to_thread(update)
        return selected, after, changed
