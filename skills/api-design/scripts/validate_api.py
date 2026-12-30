"""Inventory Markdown endpoint identities. No writes, remote loads or schema validation."""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "using-superpowers/scripts"))
from doc_content import has_content, is_unknown, values

METHODS = "get put post patch delete head options trace".split()


def yaml_paths(source):
    """Read only direct block mappings at paths/path/method/operationId."""
    stack = []
    paths = {}
    for n, line in enumerate(source.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1] if stack else None
        if stack and (parent is None or len(stack) > 3):
            continue
        match = re.match(r"([^:]+?):(?:\s+(.*))?$", line.strip())
        if not match:
            if stack and len(stack) < 3:
                raise ValueError(f"Unsupported mapping on line {n}")
            continue
        key = match[1].strip().strip("'\"")
        value = re.split(r"\s+#", " " + (match[2] or ""), maxsplit=1)[0].strip().strip("'\"")
        if key in ("$ref", "<<") and len(stack) in (1, 2):
            raise ValueError(f"Unresolved reference on line {n}")
        target = None
        if not stack and key == "paths":
            target = paths
        elif (len(stack) == 1 and key.startswith("/")) or (len(stack) == 2 and key in METHODS):
            if key in parent:
                raise ValueError(f"Duplicate {key} on line {n}")
            parent[key] = target = {}
        elif len(stack) == 3 and key == "operationId":
            if key in parent:
                raise ValueError(f"Duplicate operationId on line {n}")
            parent[key] = value
        if target is not None and value:
            raise ValueError(f"Inline or anchored mapping on line {n}")
        stack.append((indent, target))
    if not paths:
        raise ValueError("No block YAML paths found")
    return paths


def unique_mapping(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key {key}")
        obj[key] = value
    return obj


def record(index, key, value, errors):
    if key in index:
        errors.append(f"Duplicate {key} at {index[key]} and {value}")
    else:
        index[key] = value


def read_contract(source, errors, warnings):
    by_path, by_id = {}, {}
    if source.lstrip().startswith("{"):
        paths = json.loads(source, object_pairs_hook=unique_mapping).get("paths")
    else:
        warnings.append("Partial block YAML scan. Confirm with the project's OpenAPI tooling.")
        paths = yaml_paths(source)
    if not isinstance(paths, dict):
        raise ValueError("Expected an OpenAPI paths object")
    for path, item in paths.items():
        if path.startswith("x-"):
            continue
        if not path.startswith("/") or not isinstance(item, dict) or "$ref" in item:
            raise ValueError(f"Unresolved or invalid path item {path}")
        for method in METHODS:
            if method not in item:
                continue
            key = f"{method.upper()} {path}"
            op = item[method].get("operationId") if isinstance(item[method], dict) else None
            if not isinstance(op, str) or not op.strip():
                errors.append(f"{key}: missing operationId in contract")
                continue
            by_path[key] = op
            record(by_id, op, key, errors)
    return by_path, by_id


def check_messages(file, text, errors, warnings):
    """Check default error tables while allowing project-specific legacy layouts."""
    section = re.search(r"^## +9\..*?\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not section:
        return
    columns = None
    for line in section[1].splitlines():
        if not line.strip().startswith("|"):
            columns = None
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if columns is None:
            columns = {name: i for i, name in enumerate(cells)}
            if not {"Message key", "Message lỗi"} <= columns.keys():
                warnings.append(f"{file}: verify Message key and Message lỗi in legacy section 9")
                columns = {}
            continue
        if all(re.fullmatch(r":?-+:?", c) for c in cells):
            continue
        for name in ("Message key", "Message lỗi"):
            if name in columns and (columns[name] >= len(cells) or not cells[columns[name]]):
                errors.append(f"{file}: missing {name} in section 9 ({cells[0]})")


def inspect_doc(file, text, errors, warnings):
    check_messages(file, text, errors, warnings)
    title = re.search(r"^# +`?([A-Z]+) (/[^\s`]*)`?(?:\s|$)", text, re.M)
    endpoint = None
    if title and title[1].lower() in METHODS:
        endpoint = f"{title[1]} {title[2].partition('?')[0]}"
    meta = re.findall(r"^\| *operationId *\|([^|\n]+)\|", text, re.M | re.I)
    legacy = re.findall(r"`operationId: *([^ `\n]+)`", text)
    ids = [x.strip(" `") for row in meta for x in row.split(",")]
    if legacy and not meta:
        ids = legacy
        warnings.append(f"{file}: compact legacy format. Review missing sections manually.")
    else:
        sections = re.findall(r"^## +(\d+)\. +\S", text, re.M)
        if sections != [str(n) for n in range(1, 13)]:
            errors.append(f"{file}: expected sections 1–12 in order")
        for number, body in re.findall(r"^## +(\d+)\. +\S.*((?:\n(?!## ).*)*)", text, re.M):
            if not has_content(body):
                errors.append(f"{file}: section {number} has no content")
            elif count := sum(map(is_unknown, values(body))):
                warnings.append(f"{file}: section {number}: {count} filler values to resolve or explain")
        tag = re.search(r"^\| *Tag *\|([^|\n]+)\|", text, re.M | re.I)
        if not tag or tag[1].strip(" `") != file.parent.name:
            warnings.append(f"{file}: verify tag against directory")
    if not ids or not all(re.fullmatch(r"[\w.-]+", op) for op in ids):
        errors.append(f"{file}: missing or invalid operationId")
        return None, []
    if len(ids) > 1:
        warnings.append(f"{file}: grouped operations, check each method/path manually")
        endpoint = None
    elif not endpoint:
        errors.append(f"{file}: missing METHOD /path heading")
    return endpoint, ids


def validate(root, contract, report):
    errors, warnings = report["errors"], report["warnings"]
    doc_paths, docs = {}, {}
    if not root.is_dir():
        raise ValueError("Expected a design directory")
    paths, operations = read_contract(contract.read_text("utf-8-sig"), errors, warnings) if contract else ({}, {})
    files = sorted(f for f in root.rglob("*.md") if f.name.lower() != "readme.md" and not f.name.startswith("_"))
    if not files:
        errors.append("No endpoint documents found")
    for f in files:
        file = f.relative_to(root)
        if not f.resolve().is_relative_to(root.resolve()):
            errors.append(f"{file}: outside design directory")
            continue
        endpoint, ids = inspect_doc(file, f.read_text("utf-8-sig"), errors, warnings)
        if endpoint:
            record(doc_paths, endpoint, file, errors)
        for op in ids:
            record(docs, op, file, errors)
            if not contract:
                continue
            if endpoint in paths and paths[endpoint] != op:
                errors.append(f"{file}: {endpoint} expects {paths[endpoint]}, found {op}")
            elif op not in operations:
                warnings.append(f"{file}: {op} absent from contract scan. Check implementation status.")
            elif endpoint and operations[op] != endpoint:
                errors.append(f"{file}: {op} expects {operations[op]}, found {endpoint}")
            elif endpoint:
                report["matched"] += 1
    for op in sorted(operations.keys() - docs.keys()):
        warnings.append(f"{op}: no design found in scope")
    report.update(documents=len(files), operations=len(docs), contract_operations=len(operations) if contract else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--contract", type=Path)
    args = parser.parse_args()
    report = {"errors": [], "warnings": [], "matched": 0}
    try:
        validate(args.directory, args.contract, report)
    except (OSError, ValueError) as exc:
        report["errors"].append(str(exc))
    print(json.dumps(report))
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
