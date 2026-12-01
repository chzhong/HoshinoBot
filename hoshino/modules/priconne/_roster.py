import logging
from pathlib import Path

from hoshino.log import formatter
from hoshino.util import normalize_str


_ERROR_LOG = Path(__file__).with_name('CHARA_NAME_errors.log')
_error_log_initialized = False


def _write_name_errors(records, logger):
    global _error_log_initialized
    # Truncate on the first build of each process, then keep later rebuilds.
    mode = 'a' if _error_log_initialized else 'w'
    with _ERROR_LOG.open(mode, encoding='utf-8') as report:
        for name, char_id, first_id in records:
            message = f'priconne.chara.Roster: 出现重名{name}于id{char_id}与id{first_id}'
            record = logger.makeRecord(logger.name, logging.WARNING, __file__, 0, message, (), None)
            report.write(formatter.format(record) + '\n')
    _error_log_initialized = True


def rebuild_roster(index, names_by_id, logger):
    index.clear()
    records = []
    duplicates = 0
    for char_id, names in names_by_id.items():
        for alias in names:
            name = normalize_str(alias)
            if name not in index:
                index[name] = char_id
                continue
            first_id = index[name]
            records.append((name, char_id, first_id))
            if char_id == first_id:
                duplicates += 1

    level = logging.WARNING if records else logging.INFO
    try:
        _write_name_errors(records, logger)
        detail = f'明细见 {_ERROR_LOG}'
    except OSError as error:
        level = logging.WARNING
        detail = f'无法写入 {_ERROR_LOG}（{error.strerror or error}）'
    logger.log(level, '花名册别名检查：同 ID 重复 %d 条，跨 ID 冲突 %d 条。%s',
               duplicates, len(records) - duplicates, detail)
