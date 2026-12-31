"""
PCR 数据更新调度器。
- fetch_manifest_ver(): 从游戏服务器获取当前 manifest 版本
- check_and_update(): 与本地版本比较，有新版本则更新
- CLI: python -m hoshino.modules.pcrdata.updater
"""

import asyncio
import logging
import os
import re
import sys
from typing import Optional

from . import constants
from .maintenance import fetch_maintenance_status


def _get_logger(logger: Optional[logging.Logger] = None) -> logging.Logger:
    return logger or logging.getLogger(__name__)


_last_status: dict = {}


def get_cached_status() -> dict:
    return dict(_last_status)


async def fetch_manifest_ver() -> str:
    """Return the published master database version from the CN endpoint."""
    candidates = (constants.APP_VERSION, constants.DEFAULT_VERSION)
    versions = (version for version in candidates if re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6}){2}", version))
    client_version = max(versions, key=lambda version: tuple(map(int, version.split("."))))
    manifest = await asyncio.to_thread(fetch_maintenance_status, client_version)
    # required_manifest_ver is for the game session. Using it here can leave
    # the database on an older revision even when the check itself succeeds.
    manifest_ver = str(manifest.get("manifest_ver") or "")
    if not re.fullmatch(r"[0-9]{8,18}", manifest_ver) or not int(manifest_ver):
        raise ValueError("维护接口未返回有效资源版本 manifest_ver")
    _last_status.clear()
    _last_status.update(manifest)
    constants.save_manifest_version(manifest_ver)
    return manifest_ver


async def check_and_update(
    force: bool = False,
    logger: Optional[logging.Logger] = None,
) -> bool:
    """
    检查并更新数据库。
    force=True 时跳过版本比较，强制重新下载。
    logger 未指定时使用本模块 logger（CLI 等独立运行场景）。
    返回是否执行了更新。
    """
    from .assetmgr import assetmgr
    from .dbmgr import instance as db

    log = _get_logger(logger)

    try:
        ver = await fetch_manifest_ver()
    except Exception as e:
        log.error(f"fetch_manifest_ver failed: {e}")
        return False

    if not force and db.ver == ver:
        log.info(f"db is up-to-date (ver={ver})")
        return False

    log.info(f"updating db: {db.ver} -> {ver}")
    try:
        mgr = assetmgr()
        await mgr.init(ver)
        await db.update_db(mgr)
        log.info(f"db updated to ver={ver}, size={db.db_size}")
        return True
    except Exception as e:
        log.error(f"db update failed: {e}")
        return False


# ── CLI 入口 ──────────────────────────────────────────────────────────────────


async def _cli_main():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))

    print("[updater] 检查最新 manifest 版本...")
    updated = await check_and_update(force="--force" in sys.argv)
    from .dbmgr import instance as db

    if updated:
        print(
            f"[updater] 数据库已更新至 ver={db.ver}，大小={db.db_size and db.db_size // 1024}KB"
        )
    else:
        print(f"[updater] 无需更新，当前 ver={db.ver}")


if __name__ == "__main__":
    asyncio.run(_cli_main())
