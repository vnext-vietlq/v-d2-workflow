"""Read-only check for relative inline Markdown links, images and heading anchors."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

LINK = re.compile(r'!?\[[^\]\n]*\]\((<[^>\n]+>|(?:[^\s()]|\([^()\n]*\))+)(?:\s+"[^"\n]*")?\)')
CODE = chr(96)
FENCE = re.compile('^ {0,3}(' + CODE + '{3,}|~{3,})')


@lru_cache(maxsize=128)
def markdown(path):
    anchors, lines = set(), []
    fence = ''
    for n, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        match = FENCE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not line[match.end():].strip():
                fence = ''
            continue
        if match:
            fence = match[1]
            continue
        if re.match(r'^#{1,6} ', line):
            title = LINK.sub(lambda m: m[0].split(']')[0].lstrip('!['), line.lstrip('# ').strip())
            base = re.sub(r'[^\w -]', '', title.lower()).replace(' ', '-')
            anchor = base
            count = 0
            while anchor in anchors:
                count += 1
                anchor = f'{base}-{count}'
            anchors.add(anchor)
        lines.append((n, re.sub(CODE + '[^' + CODE + ']*' + CODE, '', line)))
    return anchors, lines


def check(root, source, errors, warnings):
    if not source.is_relative_to(root):
        raise ValueError('Document input outside project')
    documents = [source] if source.is_file() else sorted(source.rglob('*.md'))
    if not documents:
        errors.append('No Markdown documents found')
    for doc in documents:
        if not doc.resolve().is_relative_to(root):
            errors.append(f'External document: {doc}')
            continue
        for n, line in markdown(doc)[1]:
            for match in LINK.finditer(line):
                raw = match[1].strip('<>')
                url = urlsplit(raw)
                if url.scheme or url.netloc or url.path.startswith('/'):
                    continue
                target = (doc.parent / unquote(url.path)).resolve() if url.path else doc
                location = f'{doc.relative_to(root)}:{n}: {raw}'
                if not target.is_relative_to(root) or not target.exists():
                    errors.append(location)
                elif url.fragment and target.suffix.lower() == '.md' and target.is_file():
                    if unquote(url.fragment) not in markdown(target)[0]:
                        errors.append(location)
                elif url.fragment:
                    warnings.append('Check fragment manually: ' + location)
    return len(documents)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    errors, warnings = [], []
    count = 0
    try:
        count = check(args.root.resolve(strict=True), args.source.resolve(strict=True), errors, warnings)
    except (OSError, ValueError, RuntimeError) as exc:
        errors.append(str(exc))
    print(json.dumps(dict(documents=count, errors=errors, warnings=warnings)))
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
