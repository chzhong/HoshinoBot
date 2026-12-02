from hoshino import get_bot
from hoshino.web_admin.auth import management_policy
from hoshino.web_admin.instance import register


register(get_bot(), management_policy())
