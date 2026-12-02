"""Separate, process-local browser sessions for the two management panels."""

import asyncio
from collections import deque
from dataclasses import dataclass
import hashlib
import hmac
import ipaddress
import re
import secrets
import time
from urllib.parse import urlsplit

from quart import abort, g, jsonify, request

from hoshino import config


OTP_TTL = 300
MAX_PENDING = 1024
MAX_SESSIONS = 1024
TOKEN = re.compile(r'[A-Za-z0-9_-]{43}')


def qq_id(value):
    digits = str(value).strip()
    if not re.fullmatch(r'[1-9][0-9]{0,15}', digits):
        abort(400, '请输入有效的 QQ 号或群号。')
    return int(digits)


def group_id(value):
    text = str(value).strip().lower()
    return 'all' if text in ('all', 'su', '*') else qq_id(text)


def is_superuser(user):
    return user in config.SUPERUSERS


async def json_body():
    if not request.is_json:
        abort(400, '请求必须使用 JSON。')
    if (request.content_length or 0) > 4096 or len(await request.get_data()) > 4096:
        abort(413, '请求内容过长。')
    data = await request.get_json()
    if not isinstance(data, dict):
        abort(400, '请求内容无效。')
    return data


def cookie_digest(token, origin):
    if token and TOKEN.fullmatch(token):
        return hashlib.sha256(f'{origin}\n{token}'.encode('ascii')).hexdigest()
    return None


def admin_origin():
    return g.hoshino_admin_origin


def _cookie_name(name):
    origin = admin_origin()
    prefix = '__Secure-' if origin.startswith('https://') else ''
    suffix = hashlib.sha256(origin.encode('ascii')).hexdigest()[:16]
    return f'{prefix}{name}-{suffix}'


def read_cookie(name):
    return request.cookies.get(_cookie_name(name))


def set_cookie(response, name, token, path, age=None):
    response.set_cookie(_cookie_name(name), token, path=path, max_age=age,
                        secure=admin_origin().startswith('https://'),
                        httponly=True, samesite='Strict')


def _canonical_origin(value):
    if (not isinstance(value, str) or not value.isascii() or any(char.isspace() for char in value)
            or any(char in value for char in '\\?#')):
        raise ValueError('Invalid Web origin')
    parsed = urlsplit(value)
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.path
            or not re.fullmatch(r'(?:[a-zA-Z0-9.-]+|\[[0-9a-fA-F:.]+\])(?::[0-9]+)?', parsed.netloc)):
        raise ValueError('Invalid Web origin')
    host = parsed.hostname
    if ':' in host:
        host = f'[{ipaddress.IPv6Address(host).compressed}]'
    port = parsed.port
    if port == 0:
        raise ValueError('Invalid Web origin')
    default_port = 443 if parsed.scheme == 'https' else 80
    authority = f'{host}:{port}' if port and port != default_port else host
    return f'{parsed.scheme}://{authority}'


class WebPolicy:
    def __init__(self, origins, proxies=()):
        if isinstance(origins, str):
            origins = (origins,)
        try:
            self.origins = frozenset(_canonical_origin(value) for value in origins)
            if not self.origins:
                raise ValueError('No configured origin')
        except (TypeError, ValueError) as error:
            raise ValueError('WEB_ADMIN_ORIGINS 必须包含完整的 HTTP 或 HTTPS 地址，不含路径或尾部斜杠') from error
        self.proxies = tuple(ipaddress.ip_network(value, strict=False) for value in proxies)

    def _trusted_proxy(self):
        try:
            ip = ipaddress.ip_address(request.remote_addr)
        except ValueError:
            return False
        return any(ip in network for network in self.proxies)

    def check(self):
        scheme = request.scheme
        forwarded = request.headers.get('X-Forwarded-Proto')
        if forwarded in ('http', 'https') and self._trusted_proxy():
            scheme = forwarded
        try:
            origin = _canonical_origin(f'{scheme}://{request.host}')
        except ValueError:
            abort(403, '管理后台只允许通过已配置的地址访问。')
        if origin not in self.origins:
            abort(403, '管理后台只允许通过已配置的地址访问。')
        if request.method not in ('GET', 'HEAD') and request.headers.get('Origin') != origin:
            abort(403, '请求来源不匹配。')
        g.hoshino_admin_origin = origin

    def client(self):
        # The trusted proxy must overwrite these headers; never trust arbitrary clients.
        if self._trusted_proxy():
            try:
                return str(ipaddress.ip_address(request.headers.get('X-Real-IP', '')))
            except ValueError:
                pass
        return request.remote_addr or 'unknown'


def management_policy():
    if 'pages' not in config.MODULES_ON:
        raise ValueError('管理后台需要在 MODULES_ON 中启用 pages')
    origins = getattr(config, 'WEB_ADMIN_ORIGINS', None)
    if origins is None:
        origins = getattr(config, 'WEB_ADMIN_ORIGIN', '')
    return WebPolicy(origins,
                     getattr(config, 'WEB_ADMIN_TRUSTED_PROXIES', ()))


@dataclass
class Challenge:
    user: int
    group: int | str | None
    code: bytes
    expires: float
    attempts: int = 0
    sent: bool = False


@dataclass
class Session:
    user: int
    group: int | str | None
    csrf: str
    expires: float


class Auth:
    def __init__(self, name, path, idle_seconds, policy):
        self.path = path
        self.idle = idle_seconds
        self.policy = policy
        self.session_cookie = f'hoshino-{name}'
        self.challenge_cookie = f'hoshino-{name}-challenge'
        self.secret = secrets.token_bytes(32)
        self.pending = {}
        self.sessions = {}
        self.recent = deque()

    def _clean(self, now):
        for store in (self.pending, self.sessions):
            for key in [key for key, item in store.items() if item.expires <= now]:
                store.pop(key)
        while self.recent and self.recent[0][0] <= now - OTP_TTL:
            self.recent.popleft()

    def _sign(self, challenge_key, code):
        return hmac.digest(self.secret, f'{challenge_key}:{code}'.encode(), 'sha256')

    @staticmethod
    def _cookie_key(name):
        return cookie_digest(read_cookie(name), admin_origin())

    def _limit(self, user):
        now = time.monotonic()
        self._clean(now)
        client = self.policy.client()
        if (len(self.recent) >= MAX_PENDING
                or sum(ip == client for _, _, ip in self.recent) >= 12
                or sum(uid == user for _, uid, _ in self.recent) >= 3
                or any(uid == user and when > now - 30 for when, uid, _ in self.recent)):
            abort(429, '验证码请求过多，请稍后重试。')
        self.recent.append((now, user, client))
        return now

    async def issue(self, user, group, authorize, send):
        now = self._limit(user)
        try:
            delivery = await authorize(user, group)
        except (TimeoutError, asyncio.TimeoutError):
            abort(503, '无法确认身份，请稍后重试。')
        if delivery is None:
            abort(403, '无法为该账号申请验证码。')
        previous = self._cookie_key(self.challenge_cookie)
        self.pending.pop(previous, None)
        token = secrets.token_urlsafe(32)
        key = cookie_digest(token, admin_origin())
        code = f'{secrets.randbelow(100_000_000):08d}'
        self.pending[key] = pending = Challenge(user, group, self._sign(key, code), now + OTP_TTL)
        try:
            await send(delivery, user, code)
        except asyncio.CancelledError:
            self.pending.pop(key, None)
            raise
        except Exception:
            self.pending.pop(key, None)
            abort(503, '无法发送私聊验证码，请确认机器人在线且可以私聊。')
        pending.sent = True
        response = jsonify(sent=True, expires_in=OTP_TTL)
        set_cookie(response, self.challenge_cookie, token, self.path, age=OTP_TTL)
        return response

    async def verify(self, code, authorize, destination):
        now = time.monotonic()
        self._clean(now)
        key = self._cookie_key(self.challenge_cookie)
        pending = self.pending.get(key)
        if not pending or not pending.sent:
            abort(401, '验证码已失效，请重新申请。')
        pending.attempts += 1
        if (not isinstance(code, str) or not re.fullmatch(r'[0-9]{8}', code)
                or not hmac.compare_digest(pending.code, self._sign(key, code))):
            if pending.attempts >= 5:
                self.pending.pop(key, None)
            abort(401, '验证码错误或已失效。')
        # Consume the challenge before awaiting a new permission check.
        self.pending.pop(key, None)
        if await authorize(pending.user, pending.group) is None:
            abort(403, '当前账号没有该后台的访问权限。')
        old = self._cookie_key(self.session_cookie)
        self.sessions.pop(old, None)
        self._clean(time.monotonic())
        if len(self.sessions) >= MAX_SESSIONS:
            abort(503, '在线会话数已达上限，请稍后重试。')
        token = secrets.token_urlsafe(32)
        key = cookie_digest(token, admin_origin())
        self.sessions[key] = session = Session(pending.user, pending.group, secrets.token_urlsafe(32),
                                               time.monotonic() + self.idle)
        response = jsonify(next=destination(session))
        set_cookie(response, self.session_cookie, token, self.path)
        set_cookie(response, self.challenge_cookie, '', self.path, age=0)
        return response

    def current(self, *, required=True, touch=False, csrf=False, superuser=False):
        key = self._cookie_key(self.session_cookie)
        session = self.by_key(key, superuser=superuser)
        if not session:
            if required:
                abort(401, '请重新登录。')
            return key, None
        if csrf and not hmac.compare_digest(session.csrf.encode(), request.headers.get('X-CSRF-Token', '').encode()):
            abort(403, '请求校验失败，请刷新页面。')
        if touch:
            session.expires = time.monotonic() + self.idle
        return key, session

    def by_key(self, key, *, superuser=False):
        session = self.sessions.get(key)
        if session and (session.expires <= time.monotonic() or (superuser and not is_superuser(session.user))):
            self.sessions.pop(key, None)
            return None
        return session

    def logout(self, session_key):
        self.sessions.pop(session_key, None)
        response = jsonify(ok=True)
        set_cookie(response, self.session_cookie, '', self.path, age=0)
        return response
