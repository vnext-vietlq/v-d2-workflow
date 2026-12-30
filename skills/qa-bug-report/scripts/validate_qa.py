"""Check the default Vietnamese QA layout. Only --reserve creates a directory."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'using-superpowers/scripts'))
from doc_content import has_content

ID = re.compile(r'BUG-(\d{3,})')
IMAGE = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')
STATUSES = {'new', 'fixed', 'testing', 'close', 'cancel'}


def reserve(folder):
    """Claim a fresh ID even if another process claims the same candidate."""
    index = folder / 'bug-report.md'
    text = index.read_text(encoding='utf-8-sig') if index.exists() else ''
    numbers = [int(n) for n in ID.findall(text)]
    numbers.extend(int(m[1]) for p in folder.iterdir() if (m := ID.fullmatch(p.name)))
    number = max(numbers, default=0)
    while True:
        number += 1
        name = f'BUG-{number:03d}'
        try:
            (folder / name).mkdir()
            return name
        except FileExistsError:
            continue


def is_dated(retest):
    match = re.search(r'Ngày test lại:\*\*[ \t]*(\d{4}-\d{2}-\d{2})(?!\d)', retest)
    try:
        return bool(match and date.fromisoformat(match[1]))
    except ValueError:
        return False


def validate(folder, errors, warnings):
    index = folder / 'bug-report.md'
    if not index.is_file() or not index.resolve().is_relative_to(folder):
        errors.append('Missing or external bug-report.md')
        return
    rows = {}
    for line in index.read_text(encoding='utf-8-sig').splitlines():
        if not re.match(r'^\s*\|\s*\[?BUG-', line):
            continue
        cells = re.split(r'(?<!\\)\|', line.strip().strip('|'), maxsplit=6)
        cells = [cell.strip().strip(chr(96)) for cell in cells]
        match = re.fullmatch(r'\[(BUG-\d{3,})\]\((?:\./)?\1/README\.md\)', cells[0])
        if not match or len(cells) not in (6, 7):
            errors.append('Malformed bug row or link: ' + cells[0])
            continue
        key = match[1]
        if key in rows:
            errors.append(key + ': duplicate index row')
        rows[key] = cells

    folders = {p.name for p in folder.iterdir() if p.name.startswith('BUG-') and p.is_dir()}
    for key in sorted(folders | rows.keys()):
        path = folder / key / 'README.md'
        if key not in rows or key != f'BUG-{int(key[4:]):03d}' or key == 'BUG-000':
            errors.append(key + ': unindexed or invalid ID')
            continue
        if not path.is_file() or not path.resolve().is_relative_to(folder):
            errors.append(key + ': missing or external README.md')
            continue
        text = path.read_text(encoding='utf-8-sig')
        if not re.search(r'^# ' + key + r'\s+\S', text, re.M):
            errors.append(key + ': heading mismatch')
        header = text.partition('\n## ')[0]
        fields = re.findall(r'^- \*\*([^*]+):\*\*[ \t]*(.*)$', header, re.M)
        metadata = dict(fields)
        row = rows[key]
        label, severity = row[1:3]
        expected = [('Nhãn', label), ('Mức độ', severity)]
        if len(row) == 6:
            status = row[3]
            expected.append(('Status', status))
            if status not in STATUSES:
                errors.append(key + ': invalid status')
            if 'Đã fix' in metadata or 'Đã test' in metadata or sum(name == 'Status' for name, _ in fields) != 1:
                errors.append(key + ': expected one Status field without legacy checkboxes')
        else:
            # Keep project-owned checkbox documents readable without rewriting them.
            fix, test = row[3:5]
            expected.extend([('Đã fix', fix), ('Đã test', test)])
            if ('Status' in metadata or fix not in ('☐ Chưa', '☑ Đã fix')
                    or test not in ('☐ Chưa', '☑ Đã test') or (test == '☑ Đã test' and fix != '☑ Đã fix')):
                errors.append(key + ': invalid legacy status')
            status = 'close' if test == '☑ Đã test' else None
        for name, value in expected:
            actual = metadata.get(name, '').strip(chr(96))
            if not value or not (actual == value or (name.startswith('Đã ') and actual.startswith(value + ' '))):
                errors.append(key + ': inconsistent ' + name)
        if severity not in ('Critical', 'High', 'Medium', 'Low'):
            errors.append(key + ': unknown severity')
        _, heading, retest = text.partition('## Kiểm chứng sau fix')
        if not heading:
            errors.append(key + ': missing re-test section')
        retest = re.split(r'^## ', retest, maxsplit=1, flags=re.M)[0]
        outcomes = re.findall(r'Kết quả:\*\*[ \t]*\**(\w+)', retest)
        if status == 'close':
            if not is_dated(retest) or outcomes != ['PASS']:
                errors.append(key + ': close requires a dated PASS in the current re-test')
            evidence = re.search(r'^- \*\*Evidence sau fix:\*\*(.*)', retest, re.M | re.S)
            if len(row) == 6 and not (evidence and has_content(evidence[1])):
                errors.append(key + ': close requires re-test evidence')
            elif not IMAGE.search(retest):
                warnings.append(key + ': verify non-image re-test evidence and coverage manually')
        elif status and ('PASS' in outcomes or ('FAIL' in outcomes and status != 'new')):
            errors.append(key + ': current re-test outcome conflicts with Status')
        for target in IMAGE.findall(text):
            image = (path.parent / target).resolve()
            if not image.is_relative_to(folder) or not image.is_file():
                errors.append(key + ': missing or external image ' + target)
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--reserve', action='store_true', help='Create one empty BUG-NNN folder')
    args = parser.parse_args()
    result = {'errors': [], 'warnings': []}
    try:
        folder = args.directory.resolve(strict=True)
        if args.reserve:
            result['reserved'] = reserve(folder)
        else:
            result['reports'] = validate(folder, result['errors'], result['warnings'])
    except (OSError, ValueError, RuntimeError) as exc:
        result['errors'].append(str(exc))
    print(json.dumps(result))
    return int(bool(result['errors']))


if __name__ == '__main__':
    raise SystemExit(main())
