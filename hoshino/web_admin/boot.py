"""An in-memory view of the modules this process actually attempted to load."""

from pathlib import Path
import uuid

from .module_config import digest, loadable_entries, module_version


class Boot:
    def __init__(self, active, config_file=None):
        self.id = uuid.uuid4().hex
        self.active = tuple(active)
        self.version = module_version(active)
        try:
            self.config_version = digest(Path(config_file).read_bytes()) if config_file else None
        except OSError:
            self.config_version = None
        self.entries = {}
        self.ready = False

    def capture(self, name, directory, load):
        try:
            expected = set(loadable_entries(Path(directory)))
        except OSError:
            expected = set()
        plugins = load()
        imported = {plugin.module.__name__.rsplit('.', 1)[-1] for plugin in plugins}
        self.entries[name] = {
            'loaded': sorted(imported),
            'failed': sorted(expected - imported),
            'unavailable': not expected and not imported,
        }
        return plugins

    def missing(self, name):
        self.entries[name] = {'loaded': [], 'failed': [], 'unavailable': True}

    @property
    def failed(self):
        return [name for name, info in self.entries.items() if info['unavailable'] or info['failed']]

    async def mark_ready(self):
        self.ready = True
