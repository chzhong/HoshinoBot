"""Common Quart panel routes and response policy."""

import asyncio

from quart import Blueprint, abort, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from .auth import Auth, group_id, is_superuser, json_body, qq_id


class Panel:
    def __init__(self, name, path, bot, policy, idle, authorize, destination, *, superuser=False):
        self.path = path
        self.name = name
        self.bot = bot
        self.authorize = authorize
        self.destination = destination
        self.superuser = superuser
        self.auth = Auth(name, path, idle, policy)
        self.routes = routes = Blueprint(name, __name__, url_prefix=path, template_folder='templates')
        routes.before_request(policy.check)
        routes.after_request(self.headers)
        routes.register_error_handler(HTTPException, self.error)
        routes.add_url_rule('/api/login/code', view_func=self.issue, methods=['POST'])
        routes.add_url_rule('/api/login/verify', view_func=self.verify, methods=['POST'])
        routes.add_url_rule('/api/session', view_func=self.session)
        routes.add_url_rule('/api/logout', view_func=self.logout, methods=['POST'])

    @staticmethod
    async def headers(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Content-Security-Policy'] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
        return response

    @staticmethod
    async def error(error):
        if request.path.find('/api/') >= 0:
            return jsonify(error=error.description), error.code
        return error.description, error.code

    def current(self, **kwargs):
        return self.auth.current(superuser=self.superuser, **kwargs)

    async def html(self, *, group='', logged_in=False, restart_supported=False):
        return await render_template('hoshino_admin.html', panel=self.name, base=self.path,
                                     group=group, logged_in=logged_in, restart_supported=restart_supported)

    async def issue(self):
        body = await json_body()
        user = qq_id(body.get('qq', ''))
        group = None if self.superuser else group_id(body.get('gid', ''))
        return await self.auth.issue(user, group, self.authorize, self.send)

    async def send(self, self_id, user, code):
        await asyncio.wait_for(self.bot.send_private_msg(
            self_id=self_id, user_id=user,
            message=f'HoshinoBot 管理后台验证码：{code}。5 分钟内有效，请勿转发。'), timeout=5)

    async def verify(self):
        return await self.auth.verify((await json_body()).get('code'), self.authorize, self.destination)

    async def session(self):
        _, session = self.current()
        return jsonify(csrf=session.csrf, superuser=is_superuser(session.user), qq=str(session.user))

    async def logout(self):
        key, _ = self.current(csrf=True)
        return self.auth.logout(key)
