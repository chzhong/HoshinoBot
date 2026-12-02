from quart import Blueprint, render_template

from hoshino import config, get_bot


pages = Blueprint('pages', __name__, template_folder='templates',
                  static_folder='static', static_url_path='/web/assets')


@pages.get('/')
async def home():
    return await render_template('hoshino_home.html', xcw='xcw_web' in config.MODULES_ON)


get_bot().server_app.register_blueprint(pages)
