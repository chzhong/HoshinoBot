"""Inspect and edit the literal MODULES_ON assignment without executing it."""

import ast
from collections import Counter
from dataclasses import dataclass
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import threading
import tokenize


NAME = re.compile(r'[A-Za-z][A-Za-z0-9_]*|_[A-Za-z0-9_]+')
FOLDER_NAME = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_-]*')
ENTRY_LINE = re.compile(
    r'(?P<indent>[ \t]*)(?P<disabled>#[ \t]*)?'
    r'''(?P<literal>'[^'\\]*'|"[^"\\]*")(?P<comma>[ \t]*,)?[ \t]*(?P<comment>\#.*)?'''
)
LABEL = re.compile(r'#\s*名称\s*[:：]\s*(.*?)\s*')
PROTECTED = frozenset(('pages', 'su_admin_web'))
DEPENDENCIES = {name: ('pages',) for name in ('xcw_web', 'group_admin_web', 'su_admin_web')}
LOCK = threading.Lock()


class ConfigError(ValueError):
    pass


class StaleConfig(ConfigError):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def module_version(active):
    entries = sorted(set(active)) if isinstance(active, (set, frozenset)) else list(active)
    return digest(json.dumps(entries, ensure_ascii=True, separators=(',', ':')).encode())


def loadable_entries(directory):
    """Names recognized as ordinary module or package entries by NoneBot 1.x."""
    entries = {}
    for child in sorted(directory.iterdir()):
        if child.name.startswith('_'):
            continue
        if child.is_file() and child.suffix == '.py' and NAME.fullmatch(child.stem):
            entries.setdefault(child.stem, child)
        elif child.is_dir() and NAME.fullmatch(child.name):
            init = child / '__init__.py'
            if init.is_file():
                entries[child.name] = init
    return entries


def inventory(directory, *, include_invalid=False):
    result = {}
    for folder in sorted(directory.iterdir()):
        if not FOLDER_NAME.fullmatch(folder.name) or not folder.is_dir():
            continue
        parent = folder / '__init__.py'
        if parent.is_file() and not _valid_python(parent):
            if include_invalid:
                result[folder.name] = []
            continue
        valid = [name for name, entry in loadable_entries(folder).items() if _valid_python(entry)]
        if valid or include_invalid:
            result[folder.name] = sorted(valid)
    return result


def _valid_python(path):
    try:
        compile(path.read_bytes(), str(path), 'exec')
    except (SyntaxError, ValueError):
        return False
    return True


@dataclass(frozen=True)
class Entry:
    name: str
    enabled: bool
    label: str = ''
    row: int = 0


def _label(comment):
    match = LABEL.fullmatch(comment or '')
    return match[1] if match else (comment or '').removeprefix('#').strip()


def protected_modules(active, required):
    return (PROTECTED | required
            | {dep for name in active for dep in DEPENDENCIES.get(name, ())})


def _offset(text, row, byte_column):
    lines = text.splitlines(keepends=True)
    return sum(map(len, lines[:row - 1])) + len(lines[row - 1].encode()[:byte_column].decode())


class ModuleConfig:
    def __init__(self, raw):
        self.raw = raw
        self.revision = digest(raw)
        self.bom = raw.startswith(b'\xef\xbb\xbf')
        try:
            encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
            if encoding not in ('utf-8', 'utf-8-sig'):
                raise ConfigError('仅支持 UTF-8 配置，请手工处理。')
            text = raw.decode('utf-8-sig')
            tree = ast.parse(text)
        except (SyntaxError, UnicodeDecodeError) as error:
            raise ConfigError('配置不是有效的 UTF-8 Python 文件。') from error
        assignments = [node for node in tree.body if isinstance(node, ast.Assign)
                       and len(node.targets) == 1
                       and isinstance(node.targets[0], ast.Name)
                       and node.targets[0].id == 'MODULES_ON']
        uses = [node for node in ast.walk(tree) if isinstance(node, ast.Name)
                and node.id == 'MODULES_ON']
        if len(assignments) != 1 or len(uses) != 1:
            raise ConfigError('仅支持一个独立的 MODULES_ON 字面量赋值，请手工处理。')
        value = assignments[0].value
        begin = _offset(text, value.lineno, value.col_offset)
        end = _offset(text, value.end_lineno, value.end_col_offset)
        self.before, self.block, self.after = text[:begin], text[begin:end], text[end:]
        self.newline = '\r\n' if '\r\n' in text else '\n'
        self.lines = self.block.splitlines()
        if isinstance(value, (ast.Set, ast.List, ast.Tuple)) and self.block[0] in '{[(':
            self.kind = type(value).__name__
        elif (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
              and value.func.id == 'set' and not value.args and not value.keywords):
            self.kind = 'Set'
        else:
            raise ConfigError('仅支持集合、列表和带括号的元组字面量，请手工处理。')

        parsed = ast.parse(self.block, mode='eval').body
        comments = {token.start[0]: token.string for token in
                    tokenize.generate_tokens(io.StringIO(self.block).readline)
                    if token.type == tokenize.COMMENT}
        active = getattr(parsed, 'elts', [])
        if any(not isinstance(item, ast.Constant) or not isinstance(item.value, str) for item in active):
            raise ConfigError('MODULES_ON 含有动态表达式，请手工处理。')
        active_per_line = Counter(item.end_lineno for item in active)
        self.entries = [Entry(item.value, True, _label(comments.get(item.end_lineno))
                              if active_per_line[item.end_lineno] == 1
                              else '', item.lineno)
                        for item in active]
        for row, comment in comments.items():
            match = ENTRY_LINE.fullmatch(comment)
            if match and match['disabled']:
                self.entries.append(Entry(match['literal'][1:-1], False, _label(match['comment']), row))
        self.entries.sort(key=lambda entry: entry.row)
        self.active = [item.value for item in active]

    @property
    def version(self):
        return module_version(set(self.active) if self.kind == 'Set' else self.active)

    def effective_entries(self):
        result = {}
        for entry in self.entries:
            old = result.get(entry.name)
            if old is None:
                result[entry.name] = entry
            elif entry.enabled and not old.enabled:
                result[entry.name] = Entry(entry.name, True, entry.label or old.label, entry.row)
            elif not old.label and entry.label:
                result[entry.name] = Entry(old.name, old.enabled, entry.label, old.row)
        return result

    def _raw(self, block):
        result = (self.before + block + self.after).encode('utf-8')
        if self.bom:
            result = b'\xef\xbb\xbf' + result
        try:
            compile(result, '__bot__.py', 'exec')
        except SyntaxError as error:
            raise ConfigError('修改后的 Python 配置无法解析，请先整理或手工调整。') from error
        return result

    def _block(self, entries):
        entries = list(entries)
        if self.kind == 'Set':
            left, right = ('{', '}') if any(item.enabled for item in entries) else ('set(', ')')
        else:
            left, right = ('[', ']') if self.kind == 'List' else ('(', ')')
        prefixes = [self._line(entry) for entry in entries]
        width = max(map(len, prefixes), default=0)
        lines = [line.ljust(width) + f'  # 名称: {entry.label}' if entry.label else line
                 for line, entry in zip(prefixes, entries)]
        return self.newline.join([left, *lines, right])

    @staticmethod
    def _line(entry, indent='    '):
        prefix = '' if entry.enabled else '# '
        return f'{indent}{prefix}{entry.name!r},'

    def _protected(self, active, required):
        missing = protected_modules(active, required) - set(active)
        if missing:
            raise ConfigError('以下必需模块必须保持启用：' + '、'.join(sorted(missing)))

    def organize(self, available, required=PROTECTED):
        existing = self.effective_entries()
        entries = [existing.get(name, Entry(name, False)) for name in sorted(available)]
        active = [entry.name for entry in entries if entry.enabled]
        survivors = [name for name in self.active if name in available]
        conflicts = [name for i, name in enumerate(survivors)
                     if i >= len(active) or name != active[i]] if self.kind != 'Set' else []
        block = self._block(entries)
        before = self.block.splitlines()
        after = block.splitlines()
        info = {
            'diff': '\n'.join(difflib.unified_diff(before, after, '当前 MODULES_ON', '整理后', lineterm='')),
            'removed_enabled': sorted(set(self.active) - available.keys()),
            'added_disabled': sorted(available.keys() - existing.keys()),
            'order_conflicts': list(dict.fromkeys(conflicts)),
            'protected_missing': sorted(protected_modules(active, required) - set(active)),
        }
        return block, info

    def edit(self, name, *, enabled=None, label=None, required=PROTECTED):
        matches = [entry for entry in self.entries if entry.name == name]
        if len(matches) > 1:
            raise ConfigError('该插件有多条记录，请先预览整理。')
        if label is not None and (not isinstance(label, str) or len(label) > 80
                                  or any(not char.isprintable() for char in label)):
            raise ConfigError('显示名需为不超过 80 字的单行文本。')
        old = matches[0] if matches else Entry(name, False)
        changed = Entry(name, old.enabled if enabled is None else enabled,
                        old.label if label is None else label.strip(), old.row)
        active = [entry.name for entry in self.entries if entry.enabled and entry.name != name]
        if enabled is not None:
            self._protected(active + ([name] if changed.enabled else []), required)
        if matches and changed == old:
            return self.raw
        if len(self.lines) == 1:
            entries = [changed if entry.name == name else entry for entry in self.entries]
            if not matches:
                entries.append(changed)
            return self._raw(self._block(entries))

        lines = self.lines.copy()
        line_match = ENTRY_LINE.fullmatch(lines[old.row - 1]) if 1 < old.row < len(lines) else None
        if old.row and (not line_match or line_match['literal'][1:-1] != name):
            raise ConfigError('该条目未独占一行，请先预览整理。')
        indent = line_match['indent'] if line_match else '    '
        line = self._line(changed, indent)
        if changed.label:
            line += f'  # 名称: {changed.label}'

        if changed.enabled and not old.enabled:
            # A previously final enabled item might not carry a trailing comma.
            following = [entry for entry in self.entries if entry.enabled and entry.row > old.row]
            prior = [entry for entry in self.entries if entry.enabled and
                     (not old.row or entry.row < old.row)]
            if (not following or not old.row) and prior:
                last = prior[-1]
                match = ENTRY_LINE.fullmatch(lines[last.row - 1])
                if not match:
                    raise ConfigError('前一条目未独占一行，请先预览整理。')
                if match['comma'] is None:
                    end = match.end('literal')
                    lines[last.row - 1] = lines[last.row - 1][:end] + ',' + lines[last.row - 1][end:]
        index = old.row - 1 if old.row else len(lines) - 1
        lines[index:index + bool(old.row)] = [line]
        return self._raw(self.newline.join(lines))


class ModuleStore:
    def __init__(self, path, modules, required=()):
        self.path = Path(path)
        self.modules = Path(modules)
        self.required = frozenset(required)

    def source(self):
        return ModuleConfig(self.path.read_bytes())

    def _same_revision(self, revision):
        source = self.source()
        if source.revision != revision:
            raise StaleConfig('配置已变化，请刷新后重试。')
        return source

    def _info(self, source, folders):
        entries = source.effective_entries()
        protected = protected_modules(source.active, self.required)
        return {
            'version': source.revision,
            'pending_version': source.version,
            'modules': [{
                'name': name, 'label': entries.get(name, Entry(name, False)).label,
                'enabled': name in source.active, 'valid': bool(folders.get(name)), 'protected': name in protected,
                'directory_exists': name in folders, 'can_edit_name': bool(folders.get(name)) or name in entries,
            } for name in sorted(folders.keys() | entries.keys() | protected)],
        }

    def info(self):
        return self._info(self.source(), inventory(self.modules, include_invalid=True))

    def edit(self, revision, name, changes):
        with LOCK:
            source = self._same_revision(revision)
            if not changes or set(changes) - {'enabled', 'label'}:
                raise ConfigError('请选择要修改的字段。')
            if 'enabled' in changes and not isinstance(changes['enabled'], bool):
                raise ConfigError('启用状态无效。')
            if 'label' in changes and not isinstance(changes['label'], str):
                raise ConfigError('显示名必须为文本。')
            folders = inventory(self.modules, include_invalid=True)
            if (not isinstance(name, str) or
                    (not folders.get(name) and ('enabled' in changes or name not in source.effective_entries()))):
                raise ConfigError('该插件没有可用入口。')
            raw = source.edit(name, required=self.required, **changes)
            result = ModuleConfig(raw)
            self._save(source, raw)
            return self._info(result, folders)

    def preview(self):
        source = self.source()
        available = inventory(self.modules)
        _, info = source.organize(available, self.required)
        info.update(version=source.revision, inventory=self._fingerprint(available))
        return info

    def apply(self, revision, fingerprint):
        with LOCK:
            source = self._same_revision(revision)
            available = inventory(self.modules)
            if fingerprint != self._fingerprint(available):
                raise StaleConfig('插件目录已变化，请重新预览。')
            block, info = source.organize(available, self.required)
            if info['order_conflicts']:
                raise ConfigError('整理会改变启用插件的加载顺序。')
            if info['protected_missing']:
                raise ConfigError('整理会移除后台依赖的插件。')
            self._save(source, source._raw(block))

    @staticmethod
    def _fingerprint(available):
        return digest(json.dumps(available, sort_keys=True).encode())

    def _save(self, source, raw):
        if raw == source.raw:
            return
        # Write alongside the bind-mounted config so replacement stays atomic.
        with tempfile.NamedTemporaryFile(dir=self.path.parent, prefix='.__bot__.', delete=False) as stream:
            staged = Path(stream.name)
            try:
                os.fchmod(stream.fileno(), stat.S_IMODE(self.path.stat().st_mode))
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
                if self.path.read_bytes() != source.raw:
                    raise StaleConfig('配置已变化，请刷新后重试。')
                os.replace(staged, self.path)
            finally:
                staged.unlink(missing_ok=True)
