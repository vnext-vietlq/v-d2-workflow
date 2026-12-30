"""Shared by the document validators: tell filler such as TBD apart from written content."""
import re

UNKNOWN = {'?', 'tbd', 'tba', 'todo', 'unknown', 'chưa biết', 'chưa rõ', 'chưa xác định', 'cập nhật sau'}


def normalize(value):
    return value.strip(' \t*_`.…').casefold()


def is_unknown(value):
    return normalize(value) in UNKNOWN


def is_filler(value):
    """Blank, a lone dash or an unknown marker. A stated reason is content."""
    return normalize(value) in {'', '-', '–', '—'} or is_unknown(value)


def values(body):
    """Yield table cells, field values and prose, without headings, table headers or comments."""
    lines = re.sub(r'<!--.*?-->', '', body, flags=re.S).splitlines()
    for line, following in zip(lines, [*lines[1:], '']):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('|'):
            separator = r'\|?[ \t]*:?-+:?[ \t]*(\|[ \t]*:?-*:?[ \t]*)*'
            if not re.fullmatch(separator, line) and not re.fullmatch(separator, following.strip()):
                yield from re.split(r'(?<!\\)\|', line.strip('|'))
            continue
        line = re.sub(r'^(?:[-*+]|\d+\.)[ \t]+', '', line)
        field = re.match(r'[^:|]{1,60}:(.*)', line)
        yield field[1] if field else line


def has_content(body):
    return any(not is_filler(value) for value in values(body))
