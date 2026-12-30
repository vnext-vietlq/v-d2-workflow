"""Read-only checks for a flat directory of A-G Markdown screen designs."""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'using-superpowers/scripts'))
from doc_content import has_content, is_filler, is_unknown, values


def prose(text):
    """Ignore examples in backtick or tilde fences."""
    fence = None
    for line in text.splitlines():
        if fence:
            if re.fullmatch(r' {0,3}' + fence[0] + '{' + str(len(fence)) + r',}\s*', line):
                fence = None
        elif match := re.match(r' {0,3}(\x60{3,}|~{3,})', line):
            fence = match.group(1)
        else:
            yield line


def has_route(section):
    """Accept an explicit field or the first value in a Markdown route table."""
    field = re.search(r'^(?:-[ \t]+)?routes?:[ \t]*(\S.*)', section, re.I | re.M)
    if field and not is_filler(field[1]):
        return True
    lines = section.splitlines()
    for index, line in enumerate(lines[:-2]):
        if re.match(r'^\|[ \t]*routes?\b', line, re.I):
            cell = re.match(r'^\|([^|]*)', lines[index + 2])
            if cell and not is_filler(cell[1]):
                return True
    return False


def validate(directory, structure_only=False):
    errors, warnings = [], []
    identities = {}
    files = sorted(p for p in directory.iterdir()
                   if p.suffix.lower() == '.md' and p.name.casefold() != 'readme.md')
    if not files:
        errors.append('no screen documents found')
    for path in files:
        if path.is_symlink() or not path.is_file():
            errors.append(f'{path.name}: expected regular file')
            continue
        try:
            text = '\n'.join(prose(path.read_text(encoding='utf-8-sig')))
        except (OSError, UnicodeError) as exc:
            errors.append(f'{path.name}: {exc}')
            continue
        if re.search(r'\{\{SCREEN_[A-Z0-9_]+\}\}', text):
            errors.append(f'{path.name}: unfilled template placeholder')
        if (path.suffix != '.md' or not re.fullmatch('[A-Z0-9]+(?:-[A-Z0-9]+)*', path.stem)
                or re.fullmatch('CON|PRN|AUX|NUL|(?:COM|LPT)[1-9]', path.stem)):
            errors.append(f'{path.name}: invalid default screen filename')
        parts = re.split(r'^##[ \t]+([A-G])\.[ \t]+\S.*$', text, flags=re.M)
        if parts[1::2] != list('ABCDEFG'):
            errors.append(f'{path.name}: expected A-G exactly once, in order')
            continue
        sections = dict(zip(parts[1::2], parts[2::2]))
        for key, body in sections.items():
            if not body.strip():
                errors.append(f'{path.name}: empty section {key}')
            elif not has_content(body):
                errors.append(f'{path.name}: section {key} has no content')
            elif count := sum(map(is_unknown, values(body))):
                warnings.append(f'{path.name}: section {key}: {count} filler values to resolve or explain')
        ids = re.findall(r'^-[ \t]+SCREEN-ID:[ \t]*(.*)$', sections['A'], re.M)
        ids = [value.strip().strip('`') for value in ids]
        if ids != [path.stem]:
            errors.append(f'{path.name}: SCREEN-ID missing, repeated or filename mismatch')
        for name in {s.casefold() for s in [path.stem, *ids]}:
            if name in identities:
                errors.append(f'{path.name}: duplicate identity with {identities[name]}')
            identities[name] = path.name
        if not structure_only:
            if not has_route(sections['A']):
                errors.append(f'{path.name}: missing route or explicit route status in A')
            if not re.search(r'\bFigma\b', sections['A'], re.I):
                warnings.append(f'{path.name}: verify design evidence status in A')
            numbers = re.findall(r'^###[ \t]+(C\.\d+(?:\.\d+)*)\.?[ \t]+\S', sections['C'], re.M)
            if not numbers:
                errors.append(f'{path.name}: missing named C.n business section')
            elif len(set(numbers)) != len(numbers):
                errors.append(f'{path.name}: duplicate C.n section number')
    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--structure-only', action='store_true', help='Skip route, Figma and C.n checks')
    args = parser.parse_args()
    try:
        errors, warnings = validate(args.directory, args.structure_only)
    except OSError as exc:
        errors, warnings = [str(exc)], []
    print(json.dumps({'errors': errors, 'warnings': warnings}))
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
