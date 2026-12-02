from quart import Blueprint, render_template

from hoshino import Service, config, get_bot, priv


if 'pages' not in config.MODULES_ON:
    raise RuntimeError('xcw_web 需要先在 MODULES_ON 中启用 pages')

pages = Blueprint('xcw', __name__, template_folder='templates')
for endpoint, template in {
    'main': 'main.html', 'help': 'help.html', 'thanks': 'thanks.html',
    'about': 'about.html', 'manual': 'manual.html', '404': '404.html',
}.items():
    async def view(template=template):
        return await render_template(template)

    pages.add_url_rule(f'/xcw{endpoint}', endpoint, view)

get_bot().server_app.register_blueprint(pages)

HELP = '[网页帮助] 帮助页面的网页端\n[手册] 打开会战手册\n[主页] 浏览主页'
sv = Service('网页端', use_priv=priv.NORMAL, manage_priv=priv.ADMIN,
             enable_on_default=True, bundle='通用', help_=HELP)


def page_url(path):
    base = getattr(config, 'WEB_BASE_URL', '') or getattr(config, 'WEB_ADMIN_ORIGIN', '')
    if not base and getattr(config, 'IP', ''):
        base = f'http://{config.IP}:{config.PORT}'
    return base.rstrip('/') + path


@sv.on_fullmatch('帮助网页端')
async def help_text(bot, ev):
    await bot.send(ev, HELP, at_sender=True)


@sv.on_fullmatch('主页')
async def home_link(bot, ev):
    await bot.send(ev, page_url('/xcwmain'))


@sv.on_fullmatch('网页帮助')
async def help_link(bot, ev):
    await bot.send(ev, page_url('/xcwhelp'))


@sv.on_fullmatch('手册')
async def manual_link(bot, ev):
    await bot.send(ev, page_url('/xcwmanual'))
