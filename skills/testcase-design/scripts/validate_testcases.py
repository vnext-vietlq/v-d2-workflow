"""Read-only checks for the default Markdown test case files. Lists tests not written yet."""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'using-superpowers/scripts'))
from doc_content import is_filler

METHODS = ('UT', 'Playwright', 'Màn hình')
RESULTS = ('Untested', 'Pass', 'Fail', 'Blocked', 'Bỏ')
UNWRITTEN = 'Chưa viết'


def cells(line):
    parts = re.split(r'(?<!\\)\|', line.strip())[1:-1]
    return [part.strip() for part in parts]


def check_file(path, root, result):
    def error(message):
        result['errors'].append(f'{path.name}: {message}')

    text = path.read_text(encoding='utf-8-sig')
    if re.search(r'\{\{\w+\}\}', text):
        error('unfilled template placeholder')
    lines = text.splitlines()
    # Only rows of case tables count: the history table lists IDs in its second column.
    rows = [cells(line) for line in lines if re.match(r'\s*\|\s*TC-', line)]
    counts = dict.fromkeys((*METHODS, 'total', 'unwritten'), 0)
    seen = set()
    for row in rows:
        key = row[0] if row else ''
        if len(row) != 10 or not re.fullmatch(r'TC-\d{3,}', key):
            error(f'malformed row {key}')
            continue
        method, auto, outcome, bug = (row[i].strip('`') for i in (2, 3, 7, 8))
        name = f'{path.name} {key}'
        if key in seen:
            error(f'{key} duplicate ID')
        seen.add(key)
        result['cases'] += 1
        if method not in METHODS:
            error(f'{key} invalid Cách test')
        if outcome not in RESULTS:
            error(f'{key} invalid Kết quả')
        if outcome == 'Bỏ':
            continue
        for column, label in ((1, 'Test case'), (5, 'Các bước'), (6, 'Kết quả mong đợi')):
            if is_filler(row[column]):
                error(f'{key} {label} has no content')
        counts['total'] += 1
        if method in METHODS:
            counts[method] += 1
        if outcome == 'Fail' and not re.search(r'BUG-\d{3,}', bug):
            error(f'{key} Fail without BUG-NNN')
        if method == 'Màn hình':
            if auto != '—':
                error(f'{key} Test tự động must be — for Màn hình')
            if outcome != 'Pass':
                result['screen_pending'].append(name)
        elif auto == UNWRITTEN:
            counts['unwritten'] += 1
            if method in result['unwritten']:
                result['unwritten'][method].append(name)
            if outcome in ('Pass', 'Fail'):
                error(f'{key} {outcome} without a written test')
        else:
            target = (root / auto).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                error(f'{key} test file not found: {auto}')
            elif not re.search(rf'(?<![\w-]){re.escape(path.stem)} {key}(?!\d)', target.read_text(encoding='utf-8-sig')):
                error(f'{key} {auto} does not name {path.stem} {key}')
    if not rows:
        error('no test cases')
    header = next((i for i, line in enumerate(lines) if cells(line)[:3] == list(METHODS)), None)
    summary = cells(lines[header + 2]) if header is not None and header + 2 < len(lines) else []
    expected = [str(value) for value in counts.values()]
    if summary != expected:
        error(f'summary should be {" | ".join(expected)}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='project root that test file paths are relative to')
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    result = {'errors': [], 'cases': 0, 'unwritten': {'UT': [], 'Playwright': []}, 'screen_pending': []}
    try:
        root = args.root.resolve(strict=True)
        files = sorted(p for p in args.directory.resolve(strict=True).glob('*.md') if p.name.casefold() != 'readme.md')
        if not files:
            result['errors'].append('no test case files found')
        for path in files:
            check_file(path, root, result)
    except (OSError, ValueError) as exc:
        result['errors'].append(str(exc))
    print(json.dumps(result))
    return int(bool(result['errors']))


if __name__ == '__main__':
    raise SystemExit(main())
