"""Anonymous CN game-data version check, independent of the arena client."""

from hashlib import md5
import json
import re
from urllib.request import Request, urlopen


MAINTENANCE_URL = "https://l3-prod-all-gs-gzlj.bilibiligame.net/source_ini/get_maintenance_status?format=json"
MAINTENANCE_HEADERS = {
    # Keep these paired with the official CN server and platform. Only APP-VER
    # is supplied separately as the client updates. Do not add login headers.
    "User-Agent": "Dalvik/2.1.0 (Linux, U, Android 5.1.1, PCRT00 Build/LMY48Z)",
    "X-Unity-Version": "2021.3.20f1c1", "BATTLE-LOGIC-VERSION": "4",
    "BUNDLE-VER": "", "DEVICE": "2", "DEVICE-NAME": "OPPO PCRT00", "EXCEL-VER": "1.0.0",
    "GRAPHICS-DEVICE-NAME": "Adreno (TM) 640", "IP-ADDRESS": "10.0.2.15", "KEYCHAIN": "",
    "LOCALE": "CN", "PLATFORM-OS-VERSION": "Android OS 5.1.1 / API-22 (LMY48Z/rel.se.infra.20200612.100533)",
    "REGION-CODE": "", "SHORT-UDID": "0", "CHANNEL-ID": "1",
    "DEVICE-ID": md5(b"hoshino-pcr-roster").hexdigest(), "PLATFORM": "2", "PLATFORM-ID": "2",
    # RES-VER is client metadata, not the manifest_ver used for the database.
    "RES-VER": "10002200", "RES-KEY": "ab00a0a6dd915a052a2ef7fd649083e5",
}


def fetch_maintenance_status(client_version: str) -> dict:
    headers = {**MAINTENANCE_HEADERS, "APP-VER": client_version}
    request = Request(MAINTENANCE_URL, data=b'{"viewer_id":"0"}', headers=headers)
    limit = 1024 * 1024
    with urlopen(request, timeout=25) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("维护接口响应超过大小限制")
    try:
        response = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError("维护接口未返回有效 JSON") from None
    data = response.get("data") if isinstance(response, dict) else None
    if not isinstance(data, dict):
        raise ValueError("维护接口响应缺少有效的 data 对象")
    if data.get("server_error"):
        metadata = response.get("data_headers")
        code = str(metadata.get("result_code")) if isinstance(metadata, dict) else ""
        suffix = f"（错误码 {code}）" if re.fullmatch(r"[0-9]{1,8}", code) else ""
        raise ValueError("维护接口返回业务错误" + suffix)
    return data
