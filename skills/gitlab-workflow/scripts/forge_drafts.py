"""Offline Git snapshots, structured Markdown drafts and verified diff positions."""

import copy
import hashlib
import json
import re
import uuid
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

import forge_transport as _transport
from forge_transport import ForgeError, git


SEVERITIES = {'Critical', 'Important', 'Minor'}
VERDICTS = {'Approve', 'Need Changes', 'Suggestions', 'Insufficient Evidence'}
HUNK = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@')
PLACEHOLDER = re.compile(r'\{\{\s*([a-z_]+)\s*\}\}')
UNFINISHED = re.compile(r'\{\{.*?\}\}|\b(?:TODO|TBD|FIXME)\b|<insert\b', re.I)
SCRIPT_DIR = Path(__file__).resolve().parent


def _hash(value):
    """Hash JSON data reproducibly. @purpose Bind a draft to its content.

    @param value JSON-compatible data.
    @returns SHA-256 hexadecimal digest.
    """
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def draft_hash(draft):
    """Compute the immutable draft digest. @purpose Detect edits after preparation.

    @param draft Prepared operation including items and repository revision.
    @returns Digest excluding only the root payload_hash field.
    """
    return _hash({key: value for key, value in draft.items() if key != 'payload_hash'})


def _text(value, field):
    """Validate required prose. @purpose Reject blank or unfinished draft fields.

    @param value Candidate string. @param field Error field label.
    @returns Stripped complete prose.
    @throws ForgeError for missing text or unresolved placeholders.
    """
    if not isinstance(value, str) or not value.strip() or UNFINISHED.search(value):
        raise ForgeError('INVALID_INPUT', f'{field} requires complete nonempty text.')
    return value.strip()


def _strings(value, field, nonempty=False):
    """Validate a list of prose. @purpose Keep checks and changes structured.

    @param value Candidate list. @param field Error label.
    @param nonempty Require at least one entry.
    @returns Validated strings. @throws ForgeError for malformed input.
    """
    if not isinstance(value, list) or (nonempty and not value):
        raise ForgeError('INVALID_INPUT', f'{field} requires a list' + (' with entries.' if nonempty else '.'))
    return [_text(item, field) for item in value]


def _object(value, field):
    """Require an object. @purpose Return input errors instead of internal failures.

    @param value Candidate mapping. @param field Error label.
    @returns Mapping. @throws ForgeError for non-object input.
    """
    if not isinstance(value, dict):
        raise ForgeError('INVALID_INPUT', f'{field} requires an object.')
    return value


def _bullets(values):
    """Render prose entries. @purpose Preserve Markdown newlines.

    @param values Validated strings. @returns A list or an explicit empty value.
    """
    return '\n'.join('- ' + item for item in values) if values else 'None.'


def _marker(operation_id, item_id):
    """Format reconciliation identity. @purpose Keep operation evidence in previews.

    @param operation_id Stable operation UUID. @param item_id Stable item identifier.
    @returns Invisible Markdown marker included in posted content.
    """
    return f'<!-- fe-forge:{operation_id}:{item_id} -->'


def _draft(operation, repo, revision, request, payloads, exact_body=False):
    """Seal an offline draft. @purpose Bind each preview to exact publish payloads.

    @param operation Supported mutation name. @param repo Repository identity.
    @param revision Reviewed snapshot. @param request Request identity, if any.
    @param payloads Provider request payloads.
    @param exact_body Preserve body bytes instead of adding an operation marker.
    @returns Draft with operation markers and payload digests.
    """
    operation_id = str(uuid.uuid4())
    items = []
    for index, payload in enumerate(payloads, 1):
        payload = copy.deepcopy(payload)
        item_id = str(index)
        body_key = 'description' if 'description' in payload else 'body'
        body = payload[body_key] if exact_body else payload[body_key].rstrip() + '\n\n' + _marker(operation_id, item_id)
        payload[body_key] = body
        if operation == 'publish-review':
            for ordinal, comment in enumerate(payload.get('comments', []), 1):
                comment['body'] = comment['body'].rstrip() + '\n\n' + _marker(operation_id, f'{item_id}-{ordinal}')
        items.append({'item_id': item_id, 'body': body, 'payload': payload,
                      'payload_hash': _hash(payload)})
    draft = {'schema_version': 1, 'operation': operation, 'operation_id': operation_id,
             'provider': repo['provider'], 'repository': copy.deepcopy(repo),
             'request': copy.deepcopy(request), 'revision': copy.deepcopy(revision), 'items': items}
    if exact_body:
        draft['exact_body'] = True
    draft['payload_hash'] = draft_hash(draft)
    return draft


def _positive_line(value):
    """Check a diff line value. @purpose Exclude boolean and nonpositive coordinates.

    @param value Candidate JSON coordinate. @returns Whether it is a positive integer.
    """
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _safe_diff_path(value):
    """Check repository-relative diff paths. @purpose Reject missing or escaping targets.

    @param value Candidate JSON path. @returns Whether the path is a safe nonempty string.
    """
    return (isinstance(value, str) and bool(value.strip()) and not value.startswith(('/', '\\'))
            and '\\' not in value and not re.match(r'^[A-Za-z]:', value)
            and not any(ord(char) < 32 or ord(char) == 127 for char in value)
            and not any(part in ('', '.', '..') for part in value.split('/')))


def _validate_gitlab_range(position):
    """Validate optional GitLab range endpoints against the enclosing position.

    @purpose Reject rehashed malformed ranges before a publishing request.
    @param position Validated text position with paths and endpoint coordinates.
    @throws ForgeError for missing fields, unsafe codes, mixed sides or unordered ranges.
    """
    if 'line_range' not in position:
        return
    value = position['line_range']
    if not isinstance(value, dict) or set(value) != {'start', 'end'}:
        raise ForgeError('INVALID_DRAFT', 'GitLab line_range requires exactly start and end endpoints.')
    filename_hash = hashlib.sha1(position['new_path'].encode('utf-8')).hexdigest()
    for endpoint in value.values():
        if (not isinstance(endpoint, dict) or not {'line_code', 'type'} <= endpoint.keys()
                or set(endpoint) - {'line_code', 'type', 'old_line', 'new_line'}
                or endpoint.get('type') not in ('old', 'new')):
            raise ForgeError('INVALID_DRAFT', 'GitLab range endpoint fields are invalid.')
        side_key = endpoint['type'] + '_line'
        if not _positive_line(endpoint.get(side_key)):
            raise ForgeError('INVALID_DRAFT', 'GitLab range endpoint requires a positive coordinate on its side.')
        for key in ('old_line', 'new_line'):
            if key in endpoint and not _positive_line(endpoint[key]):
                raise ForgeError('INVALID_DRAFT', 'GitLab range coordinates must be positive integers.')
        code = endpoint.get('line_code')
        match = re.fullmatch(re.escape(filename_hash) + r'_(\d+)_(\d+)', code) if isinstance(code, str) else None
        if not match or any(key in endpoint and endpoint[key] != int(match.group(index))
                            for index, key in ((1, 'old_line'), (2, 'new_line'))):
            raise ForgeError('INVALID_DRAFT', 'GitLab range line_code does not match its file and coordinates.')
    start, end = value['start'], value['end']
    side_key = start['type'] + '_line'
    if (start['type'] != end['type'] or start[side_key] > end.get(side_key, 0)
            or any(end.get(key) != position.get(key) for key in ('old_line', 'new_line'))):
        raise ForgeError('INVALID_DRAFT', 'GitLab range must be ordered on one side and end at the position.')


def validate_draft(draft):
    """Validate a prepared mutation. @purpose Reject malformed or edited receipts input.

    @param draft JSON object loaded from an explicit prepared draft file.
    @returns The validated draft, unchanged.
    @throws ForgeError when identity, marker, shape or any payload hash is invalid.
    """
    _object(draft, 'draft')
    operations = {'publish-comment', 'publish-inline-comments', 'create-pr', 'publish-reply', 'resolve-discussion', 'publish-review'}
    if (draft.get('schema_version') != 1 or draft.get('operation') not in operations
            or draft.get('provider') not in ('github', 'gitlab')):
        raise ForgeError('INVALID_DRAFT', 'Unsupported draft schema, operation or provider.')
    try:
        uuid.UUID(draft['operation_id'])
    except (KeyError, ValueError, TypeError, AttributeError):
        raise ForgeError('INVALID_DRAFT', 'Draft operation_id must be a UUID.') from None
    repo = _object(draft.get('repository'), 'repository')
    if repo.get('provider') != draft['provider'] or not all(repo.get(key) for key in ('host', 'path', 'web_url', 'api_base')):
        raise ForgeError('INVALID_DRAFT', 'Draft repository identity is incomplete.')
    _object(draft.get('revision'), 'revision')
    for key in ('base_sha', 'head_sha'):
        if not re.fullmatch(r'[0-9a-fA-F]{40,64}', str(draft['revision'].get(key, ''))):
            raise ForgeError('INVALID_DRAFT', 'Publishing requires full reviewed base and head SHAs.')
    if draft['operation'] != 'create-pr':
        request = _object(draft.get('request'), 'request')
        if not isinstance(request.get('number'), int) or isinstance(request['number'], bool) or request['number'] < 1:
            raise ForgeError('INVALID_DRAFT', 'A remote request identity is required for publishing.')
    items = draft.get('items')
    if not isinstance(items, list) or not items or (draft['operation'] != 'publish-inline-comments' and len(items) != 1):
        raise ForgeError('INVALID_DRAFT', 'Invalid number of draft items.')
    seen = set()
    if 'exact_body' in draft and (draft['exact_body'] is not True or draft['operation'] not in ('publish-comment', 'publish-reply')):
        raise ForgeError('INVALID_DRAFT', 'Exact body is supported only for general comments and replies.')
    for item in items:
        _object(item, 'item')
        item_id = item.get('item_id')
        if not isinstance(item_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', item_id) or item_id in seen:
            raise ForgeError('INVALID_DRAFT', 'Item identifiers must be unique safe strings.')
        seen.add(item_id)
        payload = _object(item.get('payload'), 'payload')
        body_key = 'description' if draft['provider'] == 'gitlab' and draft['operation'] == 'create-pr' else 'body'
        body = payload.get(body_key)
        if (not isinstance(body, str) or body != item.get('body')
                or not body.strip()
                or (not draft.get('exact_body') and body.count(_marker(draft['operation_id'], item_id)) != 1)
                or item.get('payload_hash') != _hash(payload)):
            raise ForgeError('INVALID_DRAFT', 'Draft content, marker or item hash changed; prepare again.')
        if draft['operation'] == 'publish-comment' and set(payload) != {'body'}:
            raise ForgeError('INVALID_DRAFT', 'General comment payload contains unexpected fields.')
        if draft['operation'] in ('publish-reply', 'resolve-discussion'):
            target = payload.get('target')
            if (set(payload) != {'body', 'target'} or not isinstance(target, dict)
                    or set(target) != {'id', 'root_comment_id', 'root_body_hash', 'resolved'}
                    or not isinstance(target['id'], str) or not re.fullmatch(r'[A-Za-z0-9_=-]+', target['id'])
                    or not _positive_line(target['root_comment_id'])
                    or not re.fullmatch(r'[0-9a-f]{64}', str(target['root_body_hash']))
                    or target['resolved'] is not None and not isinstance(target['resolved'], bool)):
                raise ForgeError('INVALID_DRAFT', 'Thread action target is invalid.')
            if draft['operation'] == 'resolve-discussion' and target['resolved'] is not False:
                raise ForgeError('INVALID_DRAFT', 'Resolve requires a confirmed unresolved thread.')
        if draft['operation'] == 'publish-review':
            if (draft['provider'] != 'github' or set(payload) != {'body', 'commit_id', 'event', 'comments'}
                    or payload['event'] != 'COMMENT' or payload['commit_id'] != draft['revision']['head_sha']
                    or not isinstance(payload['comments'], list) or len(payload['comments']) > 100):
                raise ForgeError('INVALID_DRAFT', 'Only a GitHub COMMENT review at the reviewed head is supported.')
            for comment in payload['comments']:
                if (not isinstance(comment, dict) or 'commit_id' in comment
                        or not isinstance(comment.get('body'), str) or not comment['body'].strip()):
                    raise ForgeError('INVALID_DRAFT', 'Invalid nested review comment.')
                validate_draft(_draft('publish-inline-comments', repo, draft['revision'], draft['request'],
                                     [{**comment, 'commit_id': payload['commit_id']}]))
        if draft['operation'] == 'publish-inline-comments':
            if draft['provider'] == 'github':
                required = {'body', 'commit_id', 'path', 'line', 'side'}
                if (not required <= payload.keys() or payload['commit_id'] != draft['revision']['head_sha']
                        or set(payload) - required - {'start_line', 'start_side'}
                        or payload['side'] not in ('LEFT', 'RIGHT')
                        or not _positive_line(payload['line']) or not _safe_diff_path(payload['path'])
                        or ('start_line' in payload) != ('start_side' in payload)):
                    raise ForgeError('INVALID_DRAFT', 'GitHub inline payload does not match its reviewed revision.')
                if 'start_line' in payload and (not _positive_line(payload['start_line'])
                        or payload['start_side'] != payload['side'] or payload['start_line'] > payload['line']):
                    raise ForgeError('INVALID_DRAFT', 'GitHub multiline coordinates must be ordered on the same side.')
            else:
                position = _object(payload.get('position'), 'position')
                if (set(payload) != {'body', 'position'} or position.get('position_type') != 'text'
                        or set(position) - {'position_type', 'base_sha', 'start_sha', 'head_sha', 'old_path', 'new_path', 'old_line', 'new_line', 'line_range'}
                        or any(position.get(key) != draft['revision'].get(key) for key in ('base_sha', 'start_sha', 'head_sha'))
                        or not re.fullmatch(r'[0-9a-fA-F]{40,64}', str(draft['revision'].get('start_sha', '')))
                        or not draft['revision'].get('diff_version')
                        or not all(_safe_diff_path(position.get(key)) for key in ('old_path', 'new_path'))
                        or not any(key in position for key in ('old_line', 'new_line'))
                        or any(key in position and not _positive_line(position[key]) for key in ('old_line', 'new_line'))):
                    raise ForgeError('INVALID_DRAFT', 'GitLab inline payload does not match its reviewed revision.')
                _validate_gitlab_range(position)
        if draft['operation'] == 'create-pr':
            source_key, target_key = ('head', 'base') if draft['provider'] == 'github' else ('source_branch', 'target_branch')
            allowed = {'title', body_key, source_key, target_key}
            if draft['provider'] == 'github':
                allowed.add('draft')
            if (not payload.get('title') or not payload.get(source_key) or not payload.get(target_key)
                    or set(payload) != allowed
                    or payload[source_key] != draft['revision'].get('source_branch')
                    or payload[target_key] != draft['revision'].get('target_branch')
                    or payload[source_key] == payload[target_key]):
                raise ForgeError('INVALID_DRAFT', 'Create payload branch identity differs from its reviewed revision.')
            for branch in (payload[source_key], payload[target_key]):
                if (not isinstance(branch, str) or ':' in branch or branch.startswith(('-', 'refs/'))
                        or re.fullmatch(r'[0-9a-fA-F]{40,64}', branch)):
                    raise ForgeError('UNSUPPORTED', 'Cross-repository and SHA-only creation are unsupported.', 7)
    if draft.get('payload_hash') != draft_hash(draft):
        raise ForgeError('INVALID_DRAFT', 'Draft identity or revision changed; prepare again.')
    return draft


def _secret_path(path):
    """Identify common secret files. @purpose Avoid opening untracked credentials.

    @param path Repository-relative path. @returns Whether content must be excluded.
    """
    name = Path(path).name.lower()
    return (name == '.env' or name.startswith('.env.') or name.endswith(('.pem', '.key', '.p12', '.pfx'))
            or name in {'credentials', 'credentials.json', 'id_rsa', 'id_ed25519', '.npmrc', '.netrc'})


def _scope_paths(scope):
    """Normalize explicit file scope. @purpose Restrict untracked file inspection.

    @param scope Optional relative path string or list.
    @returns Relative path list. @throws ForgeError for absolute or escaping paths.
    """
    if scope is None:
        return []
    values = [scope] if isinstance(scope, str) else scope
    if not isinstance(values, list):
        raise ForgeError('INVALID_INPUT', 'scope must be relative path strings.')
    result = []
    for value in values:
        if (not isinstance(value, str) or not value or '\x00' in value or value.startswith(('/', '\\', '-', ':'))
                or re.match(r'^[A-Za-z]:', value) or '..' in value.replace('\\', '/').split('/')):
            raise ForgeError('INVALID_INPUT', 'Scope paths must stay inside the repository.')
        # Git reports repository-relative names without leading ./ or repeated separators.
        result.append(str(PurePosixPath(value.replace('\\', '/'))))
    return result


def _in_scope(path, scope):
    """Match explicit path prefixes. @purpose Keep local scope predictable.

    @param path Relative file path. @param scope Relative file/directory prefixes.
    @returns Whether a path belongs to at least one selected prefix.
    """
    return any(prefix == '.' or path == prefix or path.startswith(prefix + '/') for prefix in scope)


def _sha(ref, cwd):
    """Resolve a local commit. @purpose Capture revisions without fetching.

    @param ref Git commit-ish input. @param cwd Repository directory.
    @returns Commit SHA. @throws ForgeError for invalid refs or Git failures.
    """
    if not isinstance(ref, str) or not ref or ref.startswith('-') or '\x00' in ref:
        raise ForgeError('INVALID_INPUT', 'A valid local revision is required.')
    return git(['rev-parse', '--verify', '--end-of-options', ref + '^{commit}'], cwd).strip()


def _hunk_lines(patch):
    """Parse and verify complete unified hunks. @purpose Validate real inline targets.

    @param patch Unified diff with optional file headers.
    @returns Ordered lines containing old/new line numbers and hunk identifiers.
    @throws ForgeError for absent, malformed or truncated hunks.
    """
    if not isinstance(patch, str) or not patch.strip():
        raise ForgeError('INVALID_POSITION', 'No complete text diff is available.')
    result = []
    expected = None
    old_used = new_used = 0
    hunk_id = -1
    for raw in patch.splitlines():
        match = HUNK.match(raw)
        if match:
            if expected is not None and (old_used, new_used) != expected:
                raise ForgeError('INVALID_POSITION', 'Diff hunk is truncated or malformed.')
            old_line, old_count, new_line, new_count = match.groups()
            old_line, new_line = int(old_line), int(new_line)
            expected = (int(old_count) if old_count is not None else 1,
                        int(new_count) if new_count is not None else 1)
            old_used = new_used = 0
            hunk_id += 1
            continue
        if expected is None:
            continue
        if raw.startswith('\\ No newline at end of file'):
            continue
        if not raw or raw[0] not in ' +-':
            raise ForgeError('INVALID_POSITION', 'Diff contains incomplete or unsupported hunk data.')
        kind = raw[0]
        old = old_line if kind != '+' else None
        new = new_line if kind != '-' else None
        result.append({'old': old, 'new': new, 'old_position': old_line,
                       'new_position': new_line, 'kind': kind, 'hunk': hunk_id})
        if old is not None:
            old_used += 1
            old_line += 1
        if new is not None:
            new_used += 1
            new_line += 1
        if old_used > expected[0] or new_used > expected[1]:
            raise ForgeError('INVALID_POSITION', 'Diff hunk has inconsistent line counts.')
    if expected is None or (old_used, new_used) != expected:
        raise ForgeError('INVALID_POSITION', 'Diff hunk is missing or truncated.')
    return result


def collect_local_context(mode, repo, cwd, base=None, head='HEAD', scope=None, commit=None, parent=None):
    """Collect an offline local snapshot. @purpose Review Git changes without credentials.

    @param mode working-tree, staged, commit or branch. @param repo Optional remote identity.
    @param cwd Local repository. @param base Required comparison ref for branch mode.
    @param head Local head ref. @param scope Explicit relative untracked file scope.
    @param commit Commit to review. @param parent Explicit one-based merge parent.
    @returns Context with revision fingerprints, matching untracked patch/source hashes and coverage exclusions.
    @throws ForgeError for invalid modes/refs, Git errors or a changing snapshot.
    """
    if mode not in {'working-tree', 'staged', 'commit', 'branch'}:
        raise ForgeError('INVALID_INPUT', 'Unsupported local review mode.')
    root = Path(git(['rev-parse', '--show-toplevel'], cwd).strip()).resolve()
    scope = _scope_paths(scope)
    index_before = git(['ls-files', '--stage', '-z'], root)
    if mode in ('working-tree', 'staged') and any(record.split('\t', 1)[0].split()[-1] != '0'
            for record in index_before.split('\x00') if record):
        raise ForgeError('UNMERGED_INDEX', 'Resolve index conflicts or review an explicit commit.', 5)
    empty = hashlib.new('sha256' if git(['rev-parse', '--show-object-format'], root).strip() == 'sha256' else 'sha1', b'tree 0\x00').hexdigest()
    selected_ref = commit if mode == 'commit' else head if mode == 'branch' else 'HEAD'
    if mode == 'commit' and not commit:
        raise ForgeError('INVALID_INPUT', 'Commit review requires --commit.')
    unborn = mode in ('working-tree', 'staged') and not git(['rev-parse', '--verify', 'HEAD'], root, check=False).strip()
    head_sha = empty if unborn else _sha(selected_ref, root)
    revision = {'head_sha': head_sha, 'local_refs_only': True}
    if unborn:
        revision['unborn'] = True
    commits = []
    if mode == 'branch':
        if not base:
            raise ForgeError('INVALID_INPUT', 'Branch review requires an explicit base.')
        base_sha = _sha(base, root)
        bases = git(['merge-base', '--all', base_sha, head_sha], root).splitlines()
        if len(bases) != 1:
            raise ForgeError('AMBIGUOUS_BASE', 'A single merge-base is required; inspect history before choosing a comparison.', 5)
        merge_base = bases[0]
        revision.update(base_sha=base_sha, merge_base=merge_base)
        compare = [merge_base, head_sha]
        for line in git(['log', '--format=%H%x09%s', base_sha + '..' + head_sha], root).splitlines():
            sha, _, subject = line.partition('\t')
            commits.append({'sha': sha, 'subject': subject})
    elif mode == 'commit':
        parents = git(['rev-list', '--parents', '-n', '1', head_sha], root).split()[1:]
        if len(parents) > 1 and parent is None:
            raise ForgeError('AMBIGUOUS_PARENT', 'Merge commit review requires an explicit --parent.', 2)
        if parent is not None and (not _positive_line(parent) or parent > len(parents)):
            raise ForgeError('INVALID_INPUT', 'The selected parent does not exist.')
        base_sha = parents[(parent or 1) - 1] if parents else empty
        revision.update(base_sha=base_sha, parent=parent or (1 if parents else None))
        compare = [base_sha, head_sha]
        commits = [{'sha': head_sha, 'subject': git(['log', '-1', '--format=%s', head_sha], root).strip()}]
    else:
        revision['base_sha'] = head_sha
        compare = ['--cached', head_sha] if mode == 'staged' else [head_sha]
    diff_options = ['--no-optional-locks', '--literal-pathspecs', 'diff', '--no-ext-diff', '--no-textconv', '--find-renames']
    initial_diff = git(diff_options + ['--unified=3'] + compare + ['--'] + scope, root)
    names = git(diff_options + ['--name-status', '-z'] + compare + ['--'], root).split('\x00')
    files, missing, reasons = [], [], []
    offset = 0
    while offset < len(names) and names[offset]:
        code = names[offset]
        offset += 1
        old_path = names[offset]
        offset += 1
        new_path = names[offset] if code.startswith(('R', 'C')) else old_path
        if code.startswith(('R', 'C')):
            offset += 1
        if scope and not (_in_scope(old_path, scope) or _in_scope(new_path, scope)):
            continue
        entry = {'old_path': old_path, 'new_path': new_path,
                 'status': {'A': 'added', 'D': 'deleted', 'R': 'renamed', 'C': 'copied'}.get(code[0], 'modified'),
                 'patch': None, 'binary': False}
        if _secret_path(old_path) or _secret_path(new_path):
            missing.append(new_path)
            reasons.append('Secret-like tracked file excluded: ' + new_path)
        else:
            patch = git(diff_options + ['--unified=3'] + compare + ['--', old_path, new_path], root)
            entry['binary'] = 'Binary files ' in patch or 'GIT binary patch' in patch
            entry['patch'] = None if entry['binary'] else patch
            if entry['binary']:
                missing.append(new_path)
                reasons.append('Binary content excluded: ' + new_path)
            elif '@@ ' in patch:
                try:
                    _hunk_lines(patch)
                except ForgeError:
                    missing.append(new_path)
                    reasons.append('Incomplete text diff: ' + new_path)
            else:
                entry['metadata_only'] = True
        files.append(entry)
    untracked = []
    if mode == 'working-tree':
        untracked_names = git(['ls-files', '--others', '--exclude-standard', '-z'], root)
        for path in filter(None, untracked_names.split('\x00')):
            decision = {'path': path, 'included': False}
            disk_path = root / path
            if _secret_path(path):
                decision['reason'] = 'secret-like path'
            elif not scope or not _in_scope(path, scope):
                decision['reason'] = 'outside explicit untracked scope'
            elif disk_path.is_symlink() or not disk_path.resolve().is_relative_to(root):
                decision['reason'] = 'symlink or path escapes repository'
            elif disk_path.stat().st_size > 1024 * 1024:
                decision['reason'] = 'file exceeds 1 MiB local review limit'
            else:
                try:
                    raw = disk_path.read_bytes()
                    content = raw.decode('utf-8') if b'\x00' not in raw else None
                except (OSError, UnicodeError):
                    content = None
                if content is None:
                    decision['reason'] = 'binary or unreadable file'
                else:
                    lines = content.splitlines()
                    patch = '@@ -0,0 +1,' + str(len(lines)) + ' @@\n' + '\n'.join('+' + line for line in lines)
                    files.append({'old_path': path, 'new_path': path, 'status': 'untracked',
                                  'patch': patch, 'binary': False, 'metadata_only': not bool(lines)})
                    decision.update(included=True, reason='explicit scope', content_hash=hashlib.sha256(raw).hexdigest())
            if not decision['included']:
                missing.append(path)
                reasons.append('Untracked excluded (' + decision['reason'] + '): ' + path)
            untracked.append(decision)
        revision['untracked'] = untracked
    revision['diff_fingerprint'] = _hash({'files': files, 'untracked': untracked, 'scope': scope})
    current_head = empty if unborn and not git(['rev-parse', '--verify', 'HEAD'], root, check=False).strip() else _sha(selected_ref, root)
    if current_head != head_sha or (mode == 'branch' and _sha(base, root) != revision['base_sha']):
        raise ForgeError('STALE_REVISION', 'Local refs changed while collecting the snapshot.', 5)
    if initial_diff != git(diff_options + ['--unified=3'] + compare + ['--'] + scope, root):
        raise ForgeError('STALE_REVISION', 'Local diff changed while collecting the snapshot.', 5)
    if mode == 'working-tree':
        if untracked_names != git(['ls-files', '--others', '--exclude-standard', '-z'], root):
            raise ForgeError('STALE_REVISION', 'Untracked files changed while collecting the snapshot.', 5)
        for decision in untracked:
            if decision['included']:
                try:
                    disk_path = root / decision['path']
                    if disk_path.is_symlink() or not disk_path.resolve().is_relative_to(root):
                        raise OSError('Untracked path changed')
                    current_hash = hashlib.sha256(disk_path.read_bytes()).hexdigest()
                except OSError:
                    current_hash = None
                if current_hash != decision['content_hash']:
                    raise ForgeError('STALE_REVISION', 'Untracked content changed while collecting the snapshot.', 5)
    sources = {'head': _local_source_entries(root, mode, head_sha, index_before, untracked),
               'base': _local_source_entries(root, 'commit', revision.get('merge_base', revision.get('base_sha', head_sha)), '', [])}
    for decision in untracked:
        if decision['included']:
            entry = sources['head'][decision['path']]
            if 'content_hash' in entry and entry['content_hash'] != decision['content_hash']:
                raise ForgeError('STALE_REVISION', 'Untracked source changed after its diff was collected.', 5)
    if mode in ('working-tree', 'staged') and index_before != git(['ls-files', '--stage', '-z'], root):
        raise ForgeError('STALE_REVISION', 'Index changed during source collection.', 5)
    if initial_diff != git(diff_options + ['--unified=3'] + compare + ['--'] + scope, root):
        raise ForgeError('STALE_REVISION', 'Diff changed during source collection.', 5)
    if mode == 'working-tree' and sources['head'] != _local_source_entries(root, mode, head_sha, index_before, untracked):
        raise ForgeError('STALE_REVISION', 'Worktree changed during source collection.', 5)
    revision['source_fingerprint'] = _hash(sources)
    return {'mode': mode, 'provider': repo['provider'] if repo else None, 'repository': copy.deepcopy(repo),
            'local_repository': str(root), 'sources': sources,
            'status': {'index_fingerprint': _hash(index_before),
                       'porcelain': git(['--no-optional-locks', 'status', '--porcelain=v1', '-z', '--untracked-files=all'], root)
                       if mode in ('working-tree', 'staged') else None},
            'request': None, 'revision': revision,
            'coverage': {'status': 'partial' if missing else 'complete', 'reasons': reasons,
                         'missing_files': sorted(set(missing))}, 'files': files, 'commits': commits,
            'warnings': ['Local refs were not fetched and may be stale.']}


def _local_source_entries(root, mode, sha, index, untracked):
    """Capture source identities without changing Git state.

    @purpose Keep callers and files outside a diff at the same reviewed snapshot.
    @param root Repository root. @param mode Local scope. @param sha Pinned commit/tree.
    @param index Stage entries. @param untracked Explicit inclusion decisions.
    @returns Path-to-blob or worktree-content-hash entries, including exclusions.
    @throws ForgeError If Git cannot enumerate the pinned tree.
    """
    entries = {}
    raw = index if mode in ('staged', 'working-tree') else git(['ls-tree', '-r', '-z', sha], root)
    for record in raw.split('\x00'):
        if not record:
            continue
        metadata, path = record.split('\t', 1)
        fields = metadata.split()
        entries[path] = {'mode': fields[0], 'blob': fields[1] if mode in ('staged', 'working-tree') else fields[2]}
    if len(entries) > 10000:
        raise ForgeError('SOURCE_LIMIT', 'Source inventory exceeds 10000 paths; narrow the repository review.', 7)
    for item in untracked:
        if item['included']:
            entries[item['path']] = {'mode': '100644'}
    budget = 32 * 1024 * 1024
    for path, entry in entries.items():
        if not _safe_diff_path(path) or _secret_path(path) or entry['mode'] not in ('100644', '100755'):
            entry['excluded'] = 'secret-like, unsafe, symlink or submodule path'
        elif mode == 'working-tree':
            candidate = root / path
            try:
                if candidate.is_symlink() or not candidate.resolve().is_relative_to(root):
                    raise OSError('unsafe path')
                size = candidate.stat().st_size
                if size > min(1024 * 1024, budget):
                    raise OSError('source budget')
                raw = candidate.read_bytes()
                budget -= len(raw)
                entry['content_hash'] = hashlib.sha256(raw).hexdigest()
            except OSError:
                entry['excluded'] = 'missing, unsafe or source budget exceeded'
    return entries


def read_local_source(context, cwd, path=None, side='head', list_tree=False):
    """Read a pinned local source or inventory, including callers outside the diff.

    @purpose Never substitute unstaged disk contents for an index review.
    @param context Collected local context. @param cwd Selected repository directory.
    @param path Safe relative path. @param side base or head. @param list_tree Inventory only.
    @returns Content and blob/hash identity or a filtered tree.
    @throws ForgeError On drift, missing/excluded paths or invalid snapshots.
    @example A staged context reads its saved blob even after the worktree is edited.
    """
    root = Path(git(['rev-parse', '--show-toplevel'], cwd).strip()).resolve()
    if context.get('local_repository') != str(root) or side not in ('base', 'head'):
        raise ForgeError('CONFIG_CONFLICT', 'Source context belongs to a different repository or side.')
    sources = context.get('sources')
    if not isinstance(sources, dict) or _hash(sources) != context.get('revision', {}).get('source_fingerprint'):
        raise ForgeError('INVALID_INPUT', 'Collect a source-aware snapshot before reading files.')
    entries = sources[side]
    if list_tree:
        return {'files': [{'path': name, **entry} for name, entry in entries.items()
                          if path is None or name == path or name.startswith(path.rstrip('/') + '/')],
                'revision': context['revision']}
    if not _safe_diff_path(path) or _secret_path(path) or path not in entries:
        raise ForgeError('SOURCE_UNAVAILABLE', 'The path is absent from the reviewed source tree.', 4)
    entry = entries[path]
    if entry.get('excluded'):
        raise ForgeError('SOURCE_UNAVAILABLE', entry['excluded'], 7)
    if 'content_hash' in entry:
        candidate = root / path
        if not candidate.is_file() or candidate.is_symlink() or not candidate.resolve().is_relative_to(root) or candidate.stat().st_size > 1024 * 1024:
            raise ForgeError('STALE_REVISION', 'Worktree source changed or became unsafe.', 5)
        raw = candidate.read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry['content_hash']:
            raise ForgeError('STALE_REVISION', 'Worktree source changed after collection.', 5)
        try:
            content = raw.decode('utf-8')
        except UnicodeError:
            raise ForgeError('SOURCE_UNAVAILABLE', 'Source is not UTF-8 text.', 7) from None
    else:
        blob = entry.get('blob', '')
        if not re.fullmatch(r'[0-9a-f]{40,64}', blob):
            raise ForgeError('INVALID_INPUT', 'Invalid source blob identity.')
        if int(git(['cat-file', '-s', blob], root).strip()) > 1024 * 1024:
            raise ForgeError('SOURCE_LIMIT', 'Source exceeds 1 MiB.', 7)
        content = git(['cat-file', 'blob', blob], root)
    if '\x00' in content or '\ufffd' in content or content.startswith('version https://git-lfs.github.com/spec/'):
        raise ForgeError('SOURCE_UNAVAILABLE', 'Binary, undecodable or LFS pointer content is not full source.', 7)
    return {'path': path, 'side': side, 'content': content, 'identity': entry, 'revision': context['revision']}


def _template_path(kind, cwd=None, template=None):
    """Choose a repository template before the bundled fallback.

    @purpose Discover templates for the bound provider while preserving explicit user selection.
    @param kind pr, general or inline. @param cwd Optional repository directory.
    @param template Explicit template path, relative to cwd when supplied.
    @returns Template path and whether it is a repository/user template.
    @throws ForgeError when a selected template is missing or several candidates exist.
    """
    root = Path(cwd or '.').resolve()
    if template is not None:
        selected = Path(template)
        selected = selected if selected.is_absolute() else root / selected
        if not selected.is_file():
            raise ForgeError('INVALID_TEMPLATE', 'Selected template file does not exist.')
        return selected, True
    candidates = []
    if cwd:
        if kind == 'pr':
            if _transport.GENERATED_PROVIDER != 'gitlab':
                for directory in (root, root / '.github', root / 'docs'):
                    if directory.is_dir():
                        candidates.extend(path for path in directory.iterdir()
                                          if path.is_file() and path.name.lower() == 'pull_request_template.md')
                        for child in directory.iterdir():
                            if child.is_dir() and child.name.lower() == 'pull_request_template':
                                candidates.extend(sorted(child.glob('*.md')))
            if _transport.GENERATED_PROVIDER != 'github':
                candidates.extend(sorted((root / '.gitlab/merge_request_templates').glob('*.md')))
        else:
            name = 'review_comment_template.md' if kind == 'general' else 'inline_comment_template.md'
            directories = ('.' + _transport.GENERATED_PROVIDER,) if _transport.GENERATED_PROVIDER else ('.github', '.gitlab')
            candidates.extend(root / directory / name for directory in directories
                              if (root / directory / name).is_file())
    candidates = list(dict.fromkeys(candidates))
    if len(candidates) > 1:
        raise ForgeError('AMBIGUOUS_TEMPLATE', 'Select one repository template explicitly: '
                         + ', '.join(str(path.relative_to(root)) for path in candidates))
    if candidates:
        return candidates[0], True
    if kind == 'pr':
        return SCRIPT_DIR.parent / 'assets/pr-description-template.md', False
    return SCRIPT_DIR.parent.parent / 'requesting-code-review/assets' / (kind + '-comment-template.md'), False


def _render(kind, fields, structured, cwd=None, template=None):
    """Render validated data through a selected template.

    @purpose Preserve repository headings while enforcing complete draft content.
    @param kind Template category. @param fields Flattened validated render fields.
    @param structured Input containing optional explicit template_body mapping.
    @param cwd Repository directory. @param template Optional selected template path.
    @returns Finished Markdown without a publication marker.
    @throws ForgeError for missing resources, unresolved fields or lost repository headings.
    """
    path, repository_template = _template_path(kind, cwd, template)
    try:
        source = path.read_text(encoding='utf-8-sig')
    except (OSError, UnicodeError):
        raise ForgeError('INVALID_TEMPLATE', 'Template must be a readable UTF-8 text file.') from None
    explicit = structured.get('template_body')
    if explicit is not None:
        body = _text(explicit, 'template_body')
        heading_source = PLACEHOLDER.sub(lambda match: fields.get(match.group(1), match.group(0)), source)
        headings = re.findall(r'^\s*#{1,6}\s+.+$', heading_source, re.M)
        cursor = 0
        for heading in headings:
            found = body.find(heading.strip(), cursor)
            if found < 0:
                raise ForgeError('INVALID_TEMPLATE', 'template_body must preserve template headings and their order.')
            cursor = found + len(heading.strip())
        normalized = re.sub(r'\s+', ' ', re.sub(r'\[[ xX]\]', '[ ]', body))
        for field, rendered in fields.items():
            if not rendered or rendered == 'None.':
                continue
            for line in rendered.splitlines():
                required = re.sub(r'^\s*[-*]\s*(?:\[[ xX]\]\s*)?', '', line).strip()
                required = re.sub(r'\s+', ' ', required)
                if required and required not in normalized:
                    raise ForgeError('INVALID_TEMPLATE', f'template_body omits required content for {field}.')
    else:
        placeholders = set(PLACEHOLDER.findall(source))
        if repository_template and not placeholders:
            raise ForgeError('TEMPLATE_MAPPING_REQUIRED', 'Provide template_body mapped to the repository template headings.')
        unknown = placeholders - fields.keys()
        if unknown:
            raise ForgeError('INVALID_TEMPLATE', 'Unsupported template fields: ' + ', '.join(sorted(unknown)))
        missing = {key for key, value in fields.items() if value and value != 'None.'} - placeholders
        if missing:
            raise ForgeError('TEMPLATE_MAPPING_REQUIRED', 'Template must map required fields: ' + ', '.join(sorted(missing)))
        body = PLACEHOLDER.sub(lambda match: fields[match.group(1)], source).strip()
    if kind == 'pr':
        body = re.sub(r'(?m)^(\s*[-*]\s+)\[[xX]\]', r'\1[ ]', body)
    if UNFINISHED.search(body):
        raise ForgeError('INVALID_TEMPLATE', 'Rendered template contains unfinished placeholders.')
    return body


def _finding_fields(finding):
    """Validate a structured finding. @purpose Enforce evidence and minimal proposals.

    @param finding Severity, title, condition, impact, evidence and suggestion.
    @returns Flattened render fields. @throws ForgeError for missing fields or severity.
    """
    _object(finding, 'finding')
    fields = {key: _text(finding.get(key), key) for key in
              ('severity', 'title', 'condition', 'impact', 'evidence')}
    fields['suggestion'] = _text(finding['suggestion'], 'suggestion') if finding.get('suggestion') else 'No specific fix proposed; verify the contract before changing code.'
    if fields['severity'] not in SEVERITIES:
        raise ForgeError('INVALID_INPUT', 'severity must be Critical, Important or Minor.')
    return fields


def _context(context):
    """Validate the common context shape. @purpose Fail malformed offline input clearly.

    @param context Collected local or remote snapshot.
    @returns Validated context. @throws ForgeError for missing repository/revision/coverage.
    """
    _object(context, 'context')
    repo = context.get('repository')
    local = repo is None and context.get('local_repository') and context.get('mode') in ('working-tree', 'staged', 'commit', 'branch')
    if not local and (not isinstance(repo, dict) or context.get('provider') not in ('github', 'gitlab') or repo.get('provider') != context['provider']):
        raise ForgeError('INVALID_INPUT', 'Context provider does not match repository identity.')
    _object(context.get('revision'), 'revision')
    coverage = _object(context.get('coverage'), 'coverage')
    if coverage.get('status') not in {'complete', 'partial', 'unknown'}:
        raise ForgeError('INVALID_INPUT', 'Coverage status must be complete, partial or unknown.')
    return context


def prepare_comment(context, structured, template=None, cwd=None):
    """Prepare a general review comment offline.

    @purpose Separate structured evidence and rendered review verdict from API writes.
    @param context Reviewed snapshot. @param structured Verdict, scope, findings and checks.
    @param template Optional repository template. @param cwd Repository template search root.
    @returns Immutable comment draft with coverage and revision rendered in the body.
    @throws ForgeError for missing evidence, invalid verdict or incomplete template mapping.
    """
    _context(context)
    _object(structured, 'structured review')
    if 'exact_body' in structured:
        body = structured['exact_body']
        if not isinstance(body, str) or not body.strip() or context.get('mode') != 'request':
            raise ForgeError('INVALID_INPUT', 'Exact body requires nonempty text and a request snapshot.')
        return _draft('publish-comment', context['repository'], context['revision'], context['request'], [{'body': body}], exact_body=True)
    verdict = structured.get('verdict')
    if verdict not in VERDICTS:
        raise ForgeError('INVALID_INPUT', 'Unsupported review verdict.')
    findings = structured.get('findings')
    if not isinstance(findings, list):
        raise ForgeError('INVALID_INPUT', 'findings requires a list, including when empty.')
    rendered_findings = []
    severities = []
    for finding in findings:
        fields = _finding_fields(finding)
        position = _object(finding.get('position'), 'finding.position')
        path = _text(position.get('path'), 'position.path')
        line = position.get('line')
        if line is None:
            location = path + ' (file-level: ' + _text(position.get('reason'), 'position.reason') + ')'
        elif not isinstance(line, int) or isinstance(line, bool) or line < 1:
            raise ForgeError('INVALID_INPUT', 'Finding line must be a positive integer.')
        else:
            location = f'{path}:{line}'
        severities.append(fields['severity'])
        rendered_findings.append(f"{fields['severity']}: {fields['title']} ({location})\n"
                                 + '\n'.join(fields[key] for key in ('condition', 'impact', 'evidence', 'suggestion')))
    checks = _object(structured.get('checks'), 'checks')
    checks_ran = _strings(checks.get('ran'), 'checks.ran')
    checks_not_run = _strings(checks.get('not_run'), 'checks.not_run')
    limitations = _strings(structured.get('limitations'), 'limitations')
    coverage = context['coverage']
    if any(severity in {'Critical', 'Important'} for severity in severities) and verdict != 'Need Changes':
        raise ForgeError('INVALID_INPUT', 'Blocking findings require Need Changes.')
    if verdict == 'Approve' and (findings or coverage['status'] != 'complete' or not checks_ran):
        raise ForgeError('INVALID_INPUT', 'Approve requires complete coverage, evidence and no findings.')
    if coverage['status'] != 'complete' and not limitations:
        raise ForgeError('INVALID_INPUT', 'Incomplete coverage requires explicit review limitations.')
    fields = {'verdict': verdict, 'scope': _text(structured.get('scope'), 'scope'),
              'revision': json.dumps(context['revision'], sort_keys=True, ensure_ascii=False),
              'findings': _bullets(rendered_findings), 'checks_ran': _bullets(checks_ran),
              'checks_not_run': _bullets(checks_not_run),
              'coverage': json.dumps(coverage, sort_keys=True, ensure_ascii=False),
              'limitations': _bullets(limitations)}
    body = _render('general', fields, structured, cwd, template)
    if context.get('repository') is None:
        return {'kind': 'local-review', 'body': body, 'revision': context['revision'], 'publishable': False}
    request = context.get('request') if context.get('mode') == 'request' else None
    return _draft('publish-comment', context['repository'], context['revision'], request, [{'body': body}])


def map_inline_position(context, finding):
    """Map a finding to a verified provider position.

    @purpose Prevent stale, missing, binary or local-only hunks becoming remote comments.
    @param context Complete request context at a fixed revision.
    @param finding Finding with position.path/line/side and optional start_line/start_side.
    @returns GitHub payload fields or GitLab position object wrapped in position.
    @throws ForgeError for local context, ambiguous paths, incomplete hunks or invalid ranges.
    """
    _context(context)
    if context.get('mode') != 'request' or not context.get('request'):
        raise ForgeError('INVALID_POSITION', 'Inline drafts require a collected remote request context.')
    if context['coverage']['status'] != 'complete':
        raise ForgeError('INVALID_POSITION', 'Incomplete request coverage must be refreshed before preparing inline comments.')
    position = _object(finding.get('position'), 'position')
    path = _text(position.get('path'), 'position.path')
    side = position.get('side', 'RIGHT')
    start_side = position.get('start_side', side)
    line = position.get('line')
    start = position.get('start_line', line)
    if (side not in ('LEFT', 'RIGHT') or start_side != side or not isinstance(line, int)
            or isinstance(line, bool) or not isinstance(start, int) or isinstance(start, bool)
            or start < 1 or line < start):
        raise ForgeError('INVALID_POSITION', 'Inline ranges require positive ordered lines on the same LEFT or RIGHT side.')
    files = context.get('files')
    if not isinstance(files, list):
        raise ForgeError('INVALID_POSITION', 'Context does not contain files.')
    matches = [file for file in files if path in (file.get('old_path'), file.get('new_path'))]
    if len(matches) != 1:
        raise ForgeError('INVALID_POSITION', 'Finding path does not resolve to one reviewed file.')
    file = matches[0]
    if file.get('binary') or file.get('metadata_only') or file.get('too_large') or file.get('collapsed'):
        raise ForgeError('INVALID_POSITION', 'Binary, metadata-only or incomplete files cannot receive inline comments.')
    lines = _hunk_lines(file.get('patch'))
    side_key = 'new' if side == 'RIGHT' else 'old'
    candidates = [entry for entry in lines if entry[side_key] is not None and start <= entry[side_key] <= line]
    if (len(candidates) != line - start + 1 or len({entry['hunk'] for entry in candidates}) != 1
            or len({entry[side_key] for entry in candidates}) != len(candidates)):
        raise ForgeError('INVALID_POSITION', 'Every range line must exist in the same complete diff hunk.')
    by_line = {entry[side_key]: entry for entry in candidates}
    first, last = by_line[start], by_line[line]
    revision = context['revision']
    for key in ('base_sha', 'head_sha'):
        if not re.fullmatch(r'[0-9a-fA-F]{40,64}', str(revision.get(key, ''))):
            raise ForgeError('INVALID_POSITION', 'Request revision must contain full base and head SHAs.')
    provider_path = file.get('new_path') or file.get('old_path')
    if context['provider'] == 'github':
        payload = {'commit_id': revision['head_sha'], 'path': provider_path, 'line': line, 'side': side}
        if start != line:
            payload.update(start_line=start, start_side=side)
        return payload
    if not revision.get('diff_version') or not re.fullmatch(r'[0-9a-fA-F]{40,64}', str(revision.get('start_sha', ''))):
        raise ForgeError('INVALID_POSITION', 'GitLab request context requires a diff version and full start SHA.')
    mapped = {'position_type': 'text', 'base_sha': revision['base_sha'], 'start_sha': revision['start_sha'],
              'head_sha': revision['head_sha'], 'old_path': file['old_path'], 'new_path': file['new_path']}
    for key in ('old', 'new'):
        if last[key] is not None:
            mapped[key + '_line'] = last[key]
    if start != line:
        name_hash = hashlib.sha1(provider_path.encode('utf-8')).hexdigest()
        endpoints = {}
        for name, entry in (('start', first), ('end', last)):
            endpoint = {'line_code': f"{name_hash}_{entry['old_position']}_{entry['new_position']}",
                        'type': 'new' if side == 'RIGHT' else 'old'}
            for key in ('old', 'new'):
                if entry[key] is not None:
                    endpoint[key + '_line'] = entry[key]
            endpoints[name] = endpoint
        mapped['line_range'] = endpoints
    return {'position': mapped}


def prepare_inline_comments(context, findings, template=None, cwd=None):
    """Prepare verified inline comments without network access.

    @purpose Keep findings, actual hunk positions and stable retry markers together.
    @param context Remote request snapshot. @param findings List or object containing findings.
    @param template Optional template path. @param cwd Repository template search root.
    @returns Immutable sequential publish draft.
    @throws ForgeError for empty findings, invalid evidence, positions or templates.
    """
    if isinstance(findings, dict):
        findings = findings.get('findings')
    if not isinstance(findings, list) or not findings:
        raise ForgeError('INVALID_INPUT', 'At least one inline finding is required.')
    payloads = []
    for finding in findings:
        fields = _finding_fields(finding)
        payload = map_inline_position(context, finding)
        payload['body'] = _render('inline', fields, finding, cwd, template)
        payloads.append(payload)
    return _draft('publish-inline-comments', context['repository'], context['revision'], context['request'], payloads)


def prepare_thread_action(context, thread, action, body, exact_body=False):
    """Prepare a reply or resolution without writing to the provider.

    @purpose Bind feedback actions to one reviewed request and current thread snapshot.
    @param context Request snapshot. @param thread Collected thread state.
    @param action reply or resolve. @param body Exact reply or resolution rationale.
    @param exact_body Preserve reply bytes when requested.
    @returns Sealed draft accepted only by the corresponding mutation command.
    @throws ForgeError On missing state, unsupported action or unavailable capability.
    """
    _context(context)
    if context.get('mode') != 'request' or not context.get('request') or action not in ('reply', 'resolve'):
        raise ForgeError('INVALID_INPUT', 'Thread actions require a request context and reply or resolve action.')
    _object(thread, 'thread')
    if not isinstance(body, str) or not body.strip():
        raise ForgeError('INVALID_INPUT', 'A reply body or resolution rationale is required.')
    if action == 'resolve' and (thread.get('resolved') is not False or not thread.get('resolvable') or thread.get('can_resolve') is False):
        raise ForgeError('UNSUPPORTED', 'Thread is resolved, not resolvable or permission is unavailable.', 7)
    if action == 'reply' and thread.get('can_reply') is not True:
        raise ForgeError('UNSUPPORTED', 'Thread does not allow a reply.', 7)
    target = {key: thread.get(key) for key in ('id', 'root_comment_id', 'root_body_hash', 'resolved')}
    draft = _draft('publish-reply' if action == 'reply' else 'resolve-discussion', context['repository'],
                   context['revision'], context['request'], [{'body': body, 'target': target}], exact_body=exact_body)
    return validate_draft(draft)


def prepare_review(context, review, findings, template=None, cwd=None):
    """Prepare a GitHub COMMENT review using existing finding and position owners.

    @purpose Require a consistent verdict across summary and inline findings without creating pending drafts.
    @param context Request snapshot. @param review General structured assessment.
    @param findings Inline findings. @param template Optional summary template. @param cwd Template root.
    @returns Sealed COMMENT review draft.
    @throws ForgeError For unsupported provider, contradictory verdict, invalid findings or local-only context.
    """
    if context.get('provider') != 'github' or context.get('mode') != 'request':
        raise ForgeError('UNSUPPORTED', 'COMMENT review submission requires a GitHub request; use explicit discussions on GitLab.', 7)
    _object(review, 'review')
    if 'exact_body' in review:
        raise ForgeError('INVALID_INPUT', 'Exact body mode is limited to general comments and replies.')
    summary = prepare_comment(context, review, template, cwd)['items'][0]['body'].rsplit('\n\n<!-- fe-forge:', 1)[0]
    comments = []
    if not isinstance(findings, list):
        raise ForgeError('INVALID_INPUT', 'Inline findings must be a list, including when empty.')
    for finding in findings:
        fields = _finding_fields(finding)
        if fields['severity'] in ('Critical', 'Important') and review['verdict'] != 'Need Changes':
            raise ForgeError('INVALID_INPUT', 'Blocking inline findings require Need Changes.')
        if review['verdict'] == 'Approve':
            raise ForgeError('INVALID_INPUT', 'Approve requires no summary or inline findings.')
        position = map_inline_position(context, finding)
        position.pop('commit_id')
        comments.append({**position, 'body': _render('inline', fields, finding, cwd, None)})
    return validate_draft(_draft('publish-review', context['repository'], context['revision'], context['request'],
                                [{'body': summary, 'commit_id': context['revision']['head_sha'], 'event': 'COMMENT', 'comments': comments}]))


def _branch_ref(branch, cwd):
    """Resolve only an existing local branch. @purpose Disallow SHA-only and fork creation.

    @param branch Explicit branch name. @param cwd Repository directory.
    @returns Local branch ref. @throws ForgeError for invalid or absent branches.
    """
    if (not isinstance(branch, str) or not branch or branch.startswith(('-', 'refs/'))
            or ':' in branch or re.fullmatch(r'[0-9a-fA-F]{40,64}', branch)):
        raise ForgeError('INVALID_INPUT', 'PR source and base must be explicit same-repository branch names.')
    git(['check-ref-format', '--branch', branch], cwd)
    ref = 'refs/heads/' + branch
    git(['show-ref', '--verify', ref], cwd)
    return ref


def prepare_pr(repo, structured, cwd, source, base, template=None):
    """Prepare a same-repository PR/MR description and local branch snapshot.

    @purpose Validate required impact and developer cases without push or API writes.
    @param repo Resolved repository. @param structured Description fields and optional ticket.
    @param cwd Local repository. @param source Explicit local source branch.
    @param base Explicit local target branch. @param template Optional selected template path.
    @returns Immutable provider-specific create draft with unchecked developer cases.
    @throws ForgeError for absent branches, missing content, ambiguous templates or invalid tickets.
    """
    _object(structured, 'PR description')
    if source == base:
        raise ForgeError('INVALID_INPUT', 'Source and target branches must differ.')
    source_ref, base_ref = _branch_ref(source, cwd), _branch_ref(base, cwd)
    context = collect_local_context('branch', repo, cwd, base=base_ref, head=source_ref)
    revision = context['revision']
    revision.update(source_branch=source, target_branch=base)
    impact = _object(structured.get('impact'), 'impact')
    behavior = _object(structured.get('behavior'), 'behavior')
    level = impact.get('level')
    if level not in {'Thấp', 'Trung bình', 'Cao'}:
        raise ForgeError('INVALID_INPUT', 'impact.level must be Thấp, Trung bình or Cao.')
    dev_checks = structured.get('dev_checks')
    if not isinstance(dev_checks, list) or not dev_checks:
        raise ForgeError('INVALID_INPUT', 'At least one developer test case is required.')
    rendered_checks = []
    for check in dev_checks:
        _object(check, 'dev_checks entry')
        action = _text(check.get('action'), 'dev_checks.action')
        expected = _text(check.get('expected'), 'dev_checks.expected')
        rendered_checks.append(f'- [ ] {action} → {expected}')
    fields = {'purpose': _text(structured.get('purpose'), 'purpose'),
              'changes': _bullets(_strings(structured.get('changes'), 'changes', nonempty=True)),
              'impact_level': level, 'impact_reason': _text(impact.get('reason'), 'impact.reason'),
              'impact_direct': _text(impact.get('direct'), 'impact.direct'),
              'impact_indirect': _text(impact.get('indirect'), 'impact.indirect'),
              'impact_shared': _text(impact.get('shared'), 'impact.shared'),
              'behavior_before': _text(behavior.get('before'), 'behavior.before'),
              'behavior_after': _text(behavior.get('after'), 'behavior.after'),
              'compatibility': _text(structured.get('compatibility'), 'compatibility'),
              'migration': _text(structured.get('migration'), 'migration'),
              'dev_checks': '\n'.join(rendered_checks),
              'automatic_checks': _bullets(_strings(structured.get('automatic_checks'), 'automatic_checks')),
              'risks': _bullets(_strings(structured.get('risks'), 'risks')), 'ticket': ''}
    ticket = structured.get('ticket_url')
    if ticket is not None:
        ticket = _text(ticket, 'ticket_url')
        parsed = urlsplit(ticket)
        if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username or parsed.password:
            raise ForgeError('INVALID_INPUT', 'ticket_url must be a credential-free HTTP(S) URL.')
        fields['ticket'] = ticket
    body = _render('pr', fields, structured, cwd, template)
    title = _text(structured.get('title'), 'title')
    is_draft = structured.get('draft', False)
    if not isinstance(is_draft, bool):
        raise ForgeError('INVALID_INPUT', 'draft must be a boolean.')
    if repo['provider'] == 'github':
        payload = {'title': title, 'body': body, 'head': source, 'base': base, 'draft': is_draft}
    else:
        if is_draft and not title.lower().startswith('draft:'):
            title = 'Draft: ' + title
        payload = {'title': title, 'description': body, 'source_branch': source, 'target_branch': base}
    return _draft('create-pr', repo, revision, None, [payload])
