"""Check the default Vietnamese QA layout. Only --reserve creates a directory."""
import argparse
import json
from pathlib import Path
import re

ID = re.compile(r'BUG-(\d{3,})')
IMAGE = re.compile(r'!\[[^\]]*\]\(([^)]+)\)')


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
        if not match or len(cells) != 7:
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
        metadata = dict(re.findall(r'^- \*\*([^*]+):\*\*[ \t]*(.*)$', text, re.M))
        _, label, severity, fix, test, _, _ = rows[key]
        for name, value in [('Nhãn', label), ('Mức độ', severity), ('Đã fix', fix), ('Đã test', test)]:
            actual = metadata.get(name, '').strip(chr(96))
            if not value or not (actual == value or (name.startswith('Đã ') and actual.startswith(value + ' '))):
                errors.append(key + ': inconsistent ' + name)
        if severity not in ('Critical', 'High', 'Medium', 'Low'):
            errors.append(key + ': unknown severity')
        if fix not in ('☐ Chưa', '☑ Đã fix') or test not in ('☐ Chưa', '☑ Đã test'):
            errors.append(key + ': invalid status')
        _, heading, retest = text.partition('## Kiểm chứng sau fix')
        if not heading:
            errors.append(key + ': missing re-test section')
        if test == '☑ Đã test':
            retest = re.split(r'^## ', retest, maxsplit=1, flags=re.M)[0]
            if (fix != '☑ Đã fix' or not re.search(r'Ngày test lại:\*\*\s*\d', retest)
                    or re.findall(r'Kết quả:\*\*[ \t]*\**(\w+)', retest) != ['PASS']):
                errors.append(key + ': tested without fix, dated PASS or matching re-test')
            if not IMAGE.search(retest):
                warnings.append(key + ': verify non-image re-test evidence and coverage manually')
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
