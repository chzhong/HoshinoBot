"""Restart receipts and bounded reads from the rotating application log."""

import json
import os
from pathlib import Path
import re
import secrets
import stat
import tempfile
import time

from .auth import cookie_digest


RECEIPT_TTL = 300
CURSOR = re.compile(r'([0-9]+):([0-9]+):([0-9]+)')
LOG_CHUNK = 32 * 1024


class RestartReceipts:
    def __init__(self, instance, root=None):
        namespace = instance[:20]
        self.root = Path(root or tempfile.gettempdir()) / f'hoshino-restart-{os.geteuid()}-{namespace}'

    def _check_directory(self, *, create=False):
        if create:
            self.root.mkdir(mode=0o700, exist_ok=True)
        info = self.root.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise OSError('unsafe restart receipt directory')

    def issue(self, old_boot, expected, expected_modules, origin):
        self._check_directory(create=True)
        now = time.time()
        token = secrets.token_urlsafe(32)
        with open(self.root / f'{cookie_digest(token, origin)}.json', 'x', encoding='utf-8',
                  opener=self._private_file) as stream:
            json.dump({'previous': old_boot, 'expected': expected, 'modules': expected_modules,
                       'expires': now + RECEIPT_TTL}, stream)
        return token

    def prune(self):
        try:
            self._check_directory()
        except FileNotFoundError:
            return None
        now = time.time()
        remaining = []
        for path in self.root.glob('*.json'):
            if not re.fullmatch(r'[a-f0-9]{64}\.json', path.name):
                continue
            try:
                age = now - path.lstat().st_mtime
            except FileNotFoundError:
                continue
            if age >= RECEIPT_TTL:
                path.unlink(missing_ok=True)
            else:
                remaining.append(RECEIPT_TTL - age)
        return min(remaining, default=None)

    @staticmethod
    def _private_file(path, flags):
        return os.open(path, flags, 0o600)

    def read(self, token, origin):
        key = cookie_digest(token, origin)
        if not key:
            return None
        try:
            self._check_directory()
            path = self.root / f'{key}.json'
            ticket = json.loads(path.read_text('utf-8'))
            if ticket['expires'] <= time.time():
                path.unlink(missing_ok=True)
                return None
            return ticket
        except (OSError, ValueError, KeyError):
            return None


def read_logs(path, raw_cursor):
    """Read one bounded batch from existing files, oldest to newest after a cursor."""
    paths = [path.with_name(path.name + f'.{n}') for n in (3, 2, 1)] + [path]
    files = []
    for item in paths:
        try:
            st = item.stat()
        except FileNotFoundError:
            continue
        files.append((item, st))
    if not files:
        return None
    cursor = CURSOR.fullmatch(raw_cursor or '')
    identity = tuple(map(int, cursor.groups())) if cursor else None
    reset = False
    offset = 0
    start = len(files) - 1
    for index, (_, st) in enumerate(files):
        if identity and identity[:2] == (st.st_dev, st.st_ino) and identity[2] <= st.st_size:
            start = index
            offset = identity[2]
            break
    else:
        reset = bool(raw_cursor)
        offset = max(0, files[start][1].st_size - LOG_CHUNK)
    for index, (item, st) in enumerate(files[start:], start):
        position = offset if index == start else 0
        try:
            with item.open('rb') as stream:
                opened = os.fstat(stream.fileno())
                if (opened.st_dev, opened.st_ino) != (st.st_dev, st.st_ino):
                    continue
                stream.seek(position)
                if position and (not identity or reset):
                    stream.readline(LOG_CHUNK)
                data = stream.read(LOG_CHUNK)
                end = stream.tell()
        except FileNotFoundError:
            continue
        if not data:
            continue
        if end < opened.st_size and b'\n' in data:
            complete = data.rfind(b'\n') + 1
            end -= len(data) - complete
            data = data[:complete]
        return f'{opened.st_dev}:{opened.st_ino}:{end}', data.decode('utf-8', errors='replace'), reset
    return None
