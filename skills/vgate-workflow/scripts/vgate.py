#!/usr/bin/env python3
"""Bounded, standalone Redmine reads and explicitly authorized VGate notes (Python 3.10+)."""

from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import socket
import ssl
import sys
import tempfile
import time
from urllib import error, parse, request

JSON_LIMIT = 10 * 1024 * 1024
TOTAL_LIMIT = 20 * 1024 * 1024
BODY_LIMIT = 1024 * 1024
ENV_KEYS = ('REDMINE_URL', 'REDMINE_TOKEN', 'REDMINE_PROJECT')
SKILL_ENV = Path(__file__).resolve().parent.parent / '.env'
READ_PATH = re.compile(r'/(?:issues(?:/[1-9][0-9]*)?|projects(?:/[A-Za-z0-9_-]+(?:/memberships)?)?|issue_statuses|trackers|time_entries|enumerations/time_entry_activities|attachments/[1-9][0-9]*|users/current)\.json')
SENSITIVE = re.compile(r'(?:api[_-]?key|token|authorization|password|secret)', re.I)


class VGateError(Exception):
    """Carry a fixed, credential-free diagnostic and exit code."""

    def __init__(self, kind: str, code: int, outcome: str = 'error'):
        """Initialize safe error state.

        @purpose Avoid including server messages or request URLs in diagnostics.
        @param kind Fixed diagnostic identifier.
        @param code Contract exit code.
        @param outcome Error or unknown publication state.
        """
        super().__init__(kind)
        self.kind, self.code, self.outcome = kind, code, outcome


def now() -> str:
    """Return UTC observation time.

    @purpose Timestamp outputs and publication intent.
    @returns ISO 8601 UTC timestamp.
    """
    return datetime.now(timezone.utc).isoformat()


def positive(value) -> int:
    """Validate a positive decimal identifier.

    @purpose Reject ambiguous IDs, booleans, signs and inferred suffixes.
    @param value API integer or canonical decimal string.
    @returns Positive integer.
    @throws VGateError If the identifier is invalid.
    """
    if type(value) not in (int, str) or not re.fullmatch(r'[1-9][0-9]*', str(value)):
        raise VGateError('INVALID_ID', 2)
    return int(value)


def redact(value, secret: str = ''):
    """Redact recursive API data and literal/encoded credential forms.

    @purpose Keep diagnostics, journals and actor metadata credential-free.
    @param value JSON-compatible output.
    @param secret Configured token, never emitted.
    @returns Sanitized copy.
    """
    if isinstance(value, dict):
        return {key: '[REDACTED]' if SENSITIVE.search(str(key)) else redact(item, secret)
                for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item, secret) for item in value]
    if isinstance(value, str):
        if secret:
            for form in {secret, parse.quote(secret, safe=''), parse.quote_plus(secret)}:
                value = re.sub(re.escape(form), '[REDACTED]', value, flags=re.I)
        value = re.sub(r'(?i)((?:api[_-]?key|token|authorization|password|secret)\s*[=:]\s*)[^\s&"<>]+', r'\1[REDACTED]', value)
        value = re.sub(r'(?i)(X-Redmine-API-Key\s*:\s*)[^\r\n]+', r'\1[REDACTED]', value)
    return value


def base_url(value: str) -> str:
    """Normalize an HTTPS instance and deployment path.

    @purpose Bind credentials to one unambiguous origin and base path.
    @param value Configured instance URL.
    @returns Normalized URL without trailing slash.
    @throws VGateError For userinfo, queries, fragments or ambiguous paths.
    """
    try:
        url = parse.urlsplit(value)
        port = url.port
        if (url.scheme != 'https' or not url.hostname or url.username is not None
                or url.password is not None or url.query or url.fragment
                or re.search(r'[\s\\%?#]', value) or any(part in ('.', '..') for part in url.path.split('/'))
                or '//' in url.path or not re.fullmatch(r'[A-Za-z0-9/_.~-]*', url.path)):
            raise ValueError()
        host = url.hostname.encode('idna').decode('ascii').lower()
        if ':' in host:
            host = f'[{host}]'
        return 'https://' + host + (f':{port}' if port and port != 443 else '') + url.path.rstrip('/')
    except (ValueError, UnicodeError):
        raise VGateError('INVALID_INSTANCE', 2) from None


def external_path(value: str | Path, *, existing: bool = False) -> Path:
    """Validate an explicit external path without following symlinks.

    @purpose Exclude Git/generated projects, links and accidental overwrites.
    @param value Absolute path outside project roots.
    @param existing Require an existing regular input file when true.
    @returns Resolved path with an existing parent.
    @throws VGateError If the path is unsafe or not external.
    """
    path = Path(value)
    if not path.is_absolute() or any(item.is_symlink() for item in (path, *path.parents)):
        raise VGateError('UNSAFE_EXTERNAL_PATH', 2)
    path = path.resolve()
    for anchor in (path.parent, Path.cwd().resolve(), Path(__file__).resolve().parent):
        for root in (anchor, *anchor.parents):
            if ((root / '.git').exists() or (root / 'frontend-bootstrap.json').exists()) and path.is_relative_to(root):
                raise VGateError('PROJECT_FILE_FORBIDDEN', 2)
    if not path.parent.is_dir() or (path.exists() and not path.is_file()) or (existing and not path.is_file()):
        raise VGateError('INVALID_EXTERNAL_FILE', 2)
    return path


def load_config(env_file: str | None) -> tuple[str, str, str, str]:
    """Load one complete credential group, never merge sources.

    @purpose Prevent file tokens from being sent to a process-selected host.
    @param env_file Optional explicitly chosen external KEY=VALUE file.
    @returns Instance, token, project identifier and safe source label.
    @throws VGateError On incomplete groups or malformed external configuration.
    """
    values = {key: os.environ[key] for key in ENV_KEYS if key in os.environ}
    source = 'process'
    if not values and (env_file or SKILL_ENV.is_file() and not SKILL_ENV.is_symlink()):
        # The skill's own git-ignored .env is the only in-project file accepted (also auto-loaded).
        own = Path(env_file or SKILL_ENV).absolute() == SKILL_ENV and SKILL_ENV.is_file() and not SKILL_ENV.is_symlink()
        path = SKILL_ENV if own else external_path(env_file, existing=True)
        with path.open('rb') as handle:
            raw = handle.read(65537)
        if len(raw) > 65536:
            raise VGateError('ENV_FILE_TOO_LARGE', 2)
        values, source = {}, 'external-file'
        for line in raw.decode('utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            match = re.fullmatch(r'(REDMINE_URL|REDMINE_TOKEN|REDMINE_PROJECT)=(.*)', line)
            if not match or match[1] in values:
                raise VGateError('INVALID_ENV_FILE', 2)
            value = match[2].strip()
            if value.startswith(('"', "'")):
                if len(value) < 2 or value[-1] != value[0] or value[0] in value[1:-1]:
                    raise VGateError('INVALID_ENV_FILE', 2)
                value = value[1:-1]
            if any(char in value for char in ('$', '`', '\n', '\r')) or value.endswith(('"', "'")):
                raise VGateError('INVALID_ENV_FILE', 2)
            values[match[1]] = value
    if set(values) != set(ENV_KEYS) or any(not value or value != value.strip() for value in values.values()):
        raise VGateError('INCOMPLETE_CONFIG_GROUP', 2)
    token, project = values['REDMINE_TOKEN'], values['REDMINE_PROJECT']
    if not re.fullmatch(r'[!-~]+', token) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', project):
        raise VGateError('INVALID_CONFIG', 2)
    if project.isdigit():
        positive(project)
    return base_url(values['REDMINE_URL']), token, project, source


def issue_id(value: str, instance: str) -> int:
    """Resolve a decimal ID or exact configured issue URL.

    @purpose Reject cross-instance and encoded/conflicting ticket references.
    @param value Explicit issue ID or canonical issue URL with optional note fragment.
    @param instance Normalized configured base URL.
    @returns Numeric ID used by the API.
    @throws VGateError If the reference is ambiguous or foreign.
    """
    if re.fullmatch(r'[1-9][0-9]*', value):
        return positive(value)
    match = re.fullmatch(re.escape(instance) + r'/issues/([1-9][0-9]*)(?:#note-[1-9][0-9]*)?', value)
    if not match:
        raise VGateError('INVALID_ISSUE_REFERENCE', 2)
    return positive(match[1])


class NoRedirect(request.HTTPRedirectHandler):
    """Never forward credential-bearing requests through redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """Reject a redirect.

        @purpose Bind every request to the configured instance.
        @returns None, causing urllib to fail instead of following Location.
        """
        return None


class Client:
    """Allowlisted, bounded Redmine transport; writes are attempted once."""

    def __init__(self, instance: str, token: str):
        """Create a request budget.

        @purpose Bound cumulative reads and elapsed time per command.
        @param instance Validated HTTPS deployment URL.
        @param token API key used only in the Redmine header.
        """
        self.instance, self.token = instance, token
        self.opener = request.build_opener(NoRedirect())
        self.deadline, self.remaining = time.monotonic() + 120, TOTAL_LIMIT

    def call(self, path: str, *, query: dict | None = None, notes: str | None = None,
             binary: bool = False, limit: int = JSON_LIMIT, create: dict | None = None,
             update: dict | None = None, time_entry: dict | None = None):
        """Perform one allowed read, one issue PUT, one issue-creating POST or one time-entry POST.

        @purpose Bound network responses and preserve unknown write outcomes.
        @param path Relative allowlisted API path, or validated attachment download path.
        @param query Operation-specific fields; never credential query parameters.
        @param notes Exact approved UTF-8 note, only for PUT /issues/N.json.
        @param binary Allow a bounded attachment download.
        @param limit Maximum bytes for this response.
        @param create Approved new-issue fields, only for POST /issues.json.
        @param update Approved issue fields (status, progress, custom fields, notes), only for PUT /issues/N.json.
        @param time_entry Approved work-time fields, only for POST /time_entries.json.
        @returns Parsed JSON, download bytes, or None for a 204 acknowledgement.
        @throws VGateError On disallowed requests, transport errors or invalid protocol.
        """
        writing = notes is not None or create is not None or update is not None or time_entry is not None
        posting = create is not None or time_entry is not None
        write_path = r'/issues\.json' if create is not None else r'/time_entries\.json' if time_entry is not None else r'/issues/[1-9][0-9]*\.json'
        if (not READ_PATH.fullmatch(path) and not (binary and re.fullmatch(r'/attachments/download/[1-9][0-9]*(?:/[A-Za-z0-9_.~%-]+)?', path))
                or writing and (not re.fullmatch(write_path, path) or binary or query)):
            raise VGateError('ENDPOINT_FORBIDDEN', 2)
        allowed = {'offset', 'limit'} if path == '/projects.json' else set()
        if re.fullmatch(r'/projects/[A-Za-z0-9_-]+/memberships\.json', path):
            allowed = {'offset', 'limit'}
        if path == '/issues.json':
            allowed = {'offset', 'limit', 'project_id', 'subproject_id', 'status_id'}
        if path == '/time_entries.json':
            allowed = {'issue_id', 'limit', 'offset'}
        if re.fullmatch(r'/issues/[1-9][0-9]*\.json', path) or re.fullmatch(r'/projects/[A-Za-z0-9_-]+\.json', path):
            allowed = {'include'}
        if query and not set(query).issubset(allowed):
            raise VGateError('QUERY_FORBIDDEN', 2)
        payload = ({'time_entry': time_entry} if time_entry is not None
                   else {'issue': create if create is not None else update if update is not None else {'notes': notes}})
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8') if writing else None
        url = self.instance + path + ('?' + parse.urlencode(query) if query else '')
        headers = {'X-Redmine-API-Key': self.token, 'Accept': 'application/json'}
        if writing:
            headers['Content-Type'] = 'application/json; charset=utf-8'
        for attempt in range(1 if writing else 3):
            remaining_time = self.deadline - time.monotonic()
            if remaining_time <= 0 or self.remaining <= 0:
                raise VGateError('REQUEST_BUDGET_EXHAUSTED', 7)
            try:
                req = request.Request(url, data=data, headers=headers,
                                      method='POST' if posting else 'PUT' if writing else 'GET')
                with self.opener.open(req, timeout=min(30, remaining_time)) as response:
                    status = response.status
                    if posting:
                        if status != 201:
                            raise VGateError('UNEXPECTED_WRITE_RESPONSE', 9, 'unknown')
                        try:
                            created = json.loads(response.read(JSON_LIMIT))
                        except (ValueError, UnicodeError):
                            raise VGateError('UNEXPECTED_WRITE_RESPONSE', 9, 'unknown') from None
                        if not isinstance(created, dict):
                            raise VGateError('UNEXPECTED_WRITE_RESPONSE', 9, 'unknown')
                        return created
                    if writing:
                        if status != 204:
                            raise VGateError('UNEXPECTED_WRITE_RESPONSE', 9, 'unknown')
                        return None
                    if status != 200:
                        raise VGateError('UNEXPECTED_READ_RESPONSE', 7)
                    chunks, size = [], 0
                    cap = min(limit, self.remaining)
                    while True:
                        if time.monotonic() > self.deadline:
                            raise VGateError('READ_DEADLINE_EXCEEDED', 7)
                        chunk = response.read(min(65536, cap - size + 1))
                        if not chunk:
                            break
                        size += len(chunk)
                        self.remaining -= len(chunk)
                        if size > cap:
                            raise VGateError('RESPONSE_TOO_LARGE', 7)
                        chunks.append(chunk)
                    raw = b''.join(chunks)
                    if binary:
                        return raw
                    try:
                        result = json.loads(raw)
                    except (ValueError, UnicodeError):
                        raise VGateError('INVALID_JSON', 7) from None
                    if not isinstance(result, dict):
                        raise VGateError('INVALID_RESPONSE_SCHEMA', 7)
                    return result
            except error.HTTPError as exc:
                status = exc.code
                retry = exc.headers.get('Retry-After') if exc.headers else None
                exc.close()
                if writing:
                    if status == 408 or status >= 500:
                        raise VGateError('WRITE_OUTCOME_UNKNOWN', 9, 'unknown') from None
                    raise VGateError('WRITE_REJECTED', {401: 3, 403: 4, 404: 5}.get(status, 8)) from None
                if status in (429, 500, 502, 503, 504) and attempt < 2:
                    delay = 2 ** attempt
                    if retry:
                        try:
                            delay = max(0, int(retry)) if retry.isdigit() else max(0, (parsedate_to_datetime(retry) - datetime.now(timezone.utc)).total_seconds())
                        except (ValueError, TypeError, OverflowError):
                            raise VGateError('INVALID_RETRY_AFTER', 7) from None
                    if delay >= self.deadline - time.monotonic():
                        raise VGateError('RETRY_BUDGET_EXHAUSTED', 6 if status == 429 else 7)
                    time.sleep(delay)
                    continue
                raise VGateError('HTTP_READ_FAILED', {401: 3, 403: 4, 404: 5, 429: 6}.get(status, 7)) from None
            except (error.URLError, socket.timeout, OSError, HTTPException) as exc:
                # A transport exception after invoking open cannot prove that a PUT was not applied.
                reason = exc.reason if isinstance(exc, error.URLError) else exc
                if (not writing and attempt < 2 and not isinstance(reason, ssl.SSLError)
                        and isinstance(reason, (socket.timeout, ConnectionError))):
                    delay = 2 ** attempt
                    if delay < self.deadline - time.monotonic():
                        time.sleep(delay)
                        continue
                raise VGateError('TRANSPORT_FAILED', 9 if writing else 7, 'unknown' if writing else 'error') from None


def resolve_project(client: Client, configured: str) -> dict:
    """Fetch exactly the configured project, never search by display name.

    @purpose Bind every issue operation to a verified project ID.
    @param client Configured instance transport.
    @param configured Positive ID or exact Redmine project identifier.
    @returns Verified project object.
    @throws VGateError If the API returns a different project or invalid schema.
    """
    project = client.call(f'/projects/{configured}.json').get('project')
    if not isinstance(project, dict) or type(project.get('id')) is not int:
        raise VGateError('INVALID_PROJECT', 7)
    pid = positive(project['id'])
    if (configured.isdigit() and pid != int(configured)) or (not configured.isdigit() and project.get('identifier') != configured):
        raise VGateError('PROJECT_MISMATCH', 7)
    return project


def resolve_issue(client: Client, project: dict, iid: int) -> tuple[dict, dict]:
    """Read an issue with all available journal context and verify project membership.

    @purpose Preserve notes and property changes under the requested identity.
    @param client Configured transport.
    @param project Verified project object.
    @param iid Requested numeric issue ID.
    @returns Issue and canonical provider identity.
    @throws VGateError On mismatched IDs, malformed journals or foreign project.
    """
    issue = client.call(f'/issues/{iid}.json', query={'include': 'journals,relations,watchers,children,attachments'}).get('issue')
    if (not isinstance(issue, dict) or type(issue.get('id')) is not int or issue['id'] != iid
            or not isinstance(issue.get('project'), dict) or type(issue['project'].get('id')) is not int
            or issue['project']['id'] != project['id']):
        raise VGateError('ISSUE_PROJECT_MISMATCH', 7)
    journals = issue.get('journals', [])
    if not isinstance(journals, list) or any(not isinstance(item, dict) or type(item.get('id')) is not int or item['id'] <= 0 for item in journals):
        raise VGateError('INVALID_JOURNALS', 7)
    if len({item['id'] for item in journals}) != len(journals):
        raise VGateError('DUPLICATE_JOURNALS', 7)
    identity = {'provider': 'vgate', 'instance': client.instance, 'project_id': project['id'],
                'project_identifier': project.get('identifier'), 'issue_id': iid}
    return issue, identity


def collect(client: Client, path: str, key: str, query: dict, *, all_pages: bool, max_pages: int) -> tuple[list, dict]:
    """Collect bounded offset pages with duplicate/no-progress detection.

    @purpose Report incomplete visibility rather than silently claiming full coverage.
    @param client Budgeted transport.
    @param path Allowlisted collection endpoint.
    @param key Collection field in the JSON response.
    @param query Bound project filters, limit and starting offset.
    @param all_pages Fetch successive pages when explicitly requested.
    @param max_pages Maximum number of pages.
    @returns Collected objects and explicit coverage metadata.
    @throws VGateError If the response schema is malformed.
    """
    items, seen, offset, complete = [], set(), query['offset'], False
    reason = 'page-limit'
    for page in range(max_pages if all_pages else 1):
        try:
            payload = client.call(path, query={**query, 'offset': offset})
        except VGateError as exc:
            return items, {'complete': False, 'pages': page, 'next_offset': offset, 'reason': 'read-failed',
                           'error': {'code': exc.kind, 'exit_code': exc.code}}
        batch, total = payload.get(key), payload.get('total_count')
        if (not isinstance(batch, list) or type(total) is not int or total < 0
                or type(payload.get('offset')) is not int or payload['offset'] != offset
                or type(payload.get('limit')) is not int or not 1 <= payload['limit'] <= 100
                or len(batch) > payload['limit']
                or any(not isinstance(item, dict) or type(item.get('id')) is not int or item['id'] <= 0 for item in batch)):
            return items, {'complete': False, 'pages': page + 1, 'next_offset': offset, 'reason': 'invalid-page',
                           'error': {'code': 'INVALID_PAGE', 'exit_code': 7}}
        ids = [item['id'] for item in batch]
        if set(ids) & seen or len(set(ids)) != len(ids) or (not batch and offset < total):
            reason = 'no-progress'
            break
        seen.update(ids)
        items.extend(batch)
        offset += len(batch)
        if offset >= total:
            complete, reason = query['offset'] == 0, 'visible-results-exhausted' if query['offset'] == 0 else 'nonzero-start'
            break
    return items, {'complete': complete, 'pages': page + 1, 'next_offset': offset, 'reason': reason,
                   'visibility': 'REST permissions may hide records; concurrent edits can change pages'}


def write_receipt(path: Path, receipt: dict) -> None:
    """Atomically replace a credential-free receipt while the caller holds its lock.

    @purpose Persist intent before sending and survive interrupted result writes.
    @param path Validated external receipt path.
    @param receipt Identity, hashes and state; never note text or credentials.
    @throws OSError If durable local persistence fails.
    """
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, prefix='.vgate-', delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(receipt, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def read_receipt(path: Path, client: Client, project: dict) -> dict:
    """Validate an existing receipt before any reconciliation read.

    @purpose Reject cross-provider/instance/project recovery and malformed intent.
    @param path External receipt file.
    @param client Configured instance transport.
    @param project Verified project.
    @returns Validated receipt including original identity and comparison baseline.
    @throws VGateError If the file is missing, malformed or belongs to another target.
    """
    try:
        if not path.is_file():
            raise ValueError()
        with path.open('rb') as handle:
            raw = handle.read(JSON_LIMIT + 1)
        if len(raw) > JSON_LIMIT:
            raise ValueError()
        receipt = json.loads(raw.decode('utf-8'))
        identity = receipt['identity']
        if (type(receipt['schema_version']) is not int or receipt['schema_version'] != 1 or identity['provider'] != 'vgate'
                or identity['instance'] != client.instance or type(identity['project_id']) is not int
                or identity['project_id'] != project['id']
                or receipt['state'] not in ('sending', 'unknown', 'accepted', 'rejected')
                or not re.fullmatch(r'[0-9a-f]{64}', receipt['body_sha256'])
                or type(receipt['body_bytes']) is not int or not 0 < receipt['body_bytes'] <= BODY_LIMIT
                or not isinstance(receipt['baseline_journal_ids'], list)
                or datetime.fromisoformat(receipt['started_at']).tzinfo is None):
            raise ValueError()
        for value in (identity['issue_id'], receipt['actor_id'], *receipt['baseline_journal_ids']):
            if type(value) is not int:
                raise ValueError()
            positive(value)
        return receipt
    except (KeyError, TypeError, ValueError, OSError, VGateError):
        raise VGateError('INVALID_OR_FOREIGN_RECEIPT', 2) from None


def candidates(issue: dict, receipt: dict) -> list[int]:
    """Find observed notes matching the baseline, actor, exact body hash and time.

    @purpose Supply evidence without attributing an identical concurrent note to this PUT.
    @param issue Fresh issue journals visible to the actor.
    @param receipt Original credential-free intent.
    @returns Candidate journal IDs, never a claim of causation or failure.
    """
    found = []
    for journal in issue.get('journals', []):
        try:
            created = datetime.fromisoformat(journal.get('created_on', '').replace('Z', '+00:00'))
            started = datetime.fromisoformat(receipt['started_at'])
            body = journal.get('notes', '').encode('utf-8')
            if (journal['id'] not in receipt['baseline_journal_ids']
                    and journal.get('user', {}).get('id') == receipt['actor_id']
                    and created.tzinfo and created >= started.replace(microsecond=0)
                    and len(body) == receipt['body_bytes']
                    and hashlib.sha256(body).hexdigest() == receipt['body_sha256']):
                found.append(journal['id'])
        except (ValueError, TypeError, AttributeError):
            continue
    return found


def recover(client: Client, project: dict, receipt_path: Path, target: str | None) -> tuple[dict, dict]:
    """Perform GET-only reconciliation of the receipt's original target.

    @purpose Leave unknown outcomes unresolved when observation cannot prove attribution.
    @param client Configured transport.
    @param project Verified project.
    @param receipt_path Original external intent receipt.
    @param target Optional reference that must match the original issue.
    @returns Identity and evidence, without changing receipt state or sending a PUT.
    @throws VGateError On invalid receipt or target conflict; read failures retain prior acknowledgement.
    """
    receipt = read_receipt(receipt_path, client, project)
    iid = receipt['identity']['issue_id']
    if target is not None and issue_id(target, client.instance) != iid:
        raise VGateError('RECONCILE_TARGET_MISMATCH', 2)
    data = {'state': receipt['state'], 'http_acknowledged': receipt['state'] == 'accepted',
            'candidate_journal_ids': [], 'note_verified': False,
            'attribution': 'Candidates are observations, not proof of this attempt. No candidates does not prove failure.',
            'retry_allowed': False}
    try:
        issue, identity = resolve_issue(client, project, iid)
        data['candidate_journal_ids'] = candidates(issue, receipt)
    except VGateError as exc:
        identity = receipt['identity']
        data['read_error'] = {'code': exc.kind, 'exit_code': exc.code}
    return identity, data


def publish(client: Client, project: dict, iid: int, body_file: str, receipt_file: str, result: dict) -> None:
    """Send exact approved notes once after persisting identity and baseline.

    @purpose Separate durable intent, HTTP acknowledgement and uncertain journal attribution.
    @param client Instance-bound transport.
    @param project Verified configured project.
    @param iid Explicit target issue ID.
    @param body_file UTF-8 text file containing the approved note.
    @param receipt_file New external path reserved for this single attempt.
    @param result Output envelope updated even when post-send persistence fails.
    @throws VGateError Before sending on local errors or after a rejected/unknown write.
    """
    receipt_path = external_path(receipt_file)
    lock = external_path(str(receipt_path) + '.lock')
    body_path = Path(body_file).absolute()
    if (body_path.resolve() in (receipt_path, lock) or any(item.is_symlink() for item in (body_path, *body_path.parents))
            or not body_path.is_file() or body_path.stat().st_size > BODY_LIMIT):
        raise VGateError('INVALID_BODY_FILE', 2)
    with body_path.open('rb') as handle:
        raw = handle.read(BODY_LIMIT + 1)
    try:
        body = raw.decode('utf-8')
    except UnicodeError:
        raise VGateError('BODY_MUST_BE_UTF8', 2) from None
    if not body.strip() or len(raw) > BODY_LIMIT or redact(body, client.token) != body:
        raise VGateError('EMPTY_OR_SECRET_BODY', 2)
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise VGateError('RECEIPT_LOCKED_RECONCILE_ONLY', 2) from None
    os.close(descriptor)
    try:
        if receipt_path.exists():
            raise VGateError('RECEIPT_EXISTS_RECONCILE_ONLY', 2)
        issue, identity = resolve_issue(client, project, iid)
        if 'journals' not in issue:
            raise VGateError('JOURNAL_BASELINE_UNAVAILABLE', 10)
        actor = client.call('/users/current.json').get('user')
        if not isinstance(actor, dict) or type(actor.get('id')) is not int:
            raise VGateError('ACTOR_UNAVAILABLE', 7)
        receipt = {'schema_version': 1, 'identity': identity, 'actor_id': positive(actor['id']),
                   'baseline_journal_ids': [item['id'] for item in issue['journals']],
                   'started_at': now(), 'body_sha256': hashlib.sha256(raw).hexdigest(),
                   'body_bytes': len(raw), 'state': 'sending'}
        result['identity'] = identity
        write_receipt(receipt_path, receipt)
        failure = None
        try:
            client.call(f'/issues/{iid}.json', notes=body)
            receipt['state'] = 'accepted'
            result['outcome'] = 'accepted'
        except VGateError as exc:
            receipt['state'] = 'unknown' if exc.outcome == 'unknown' else 'rejected'
            result['outcome'] = receipt['state']
            failure = exc
        result['data'] = {'state': receipt['state'], 'http_acknowledged': receipt['state'] == 'accepted',
                          'journal_id': None, 'note_verified': False, 'receipt': str(receipt_path), 'retry_allowed': False}
        try:
            write_receipt(receipt_path, receipt)
        except OSError:
            result['warnings'].append('Result receipt could not be persisted; original intent remains. Reconcile before any new action.')
        if failure:
            raise failure
        try:
            fresh, _ = resolve_issue(client, project, iid)
            result['data']['candidate_journal_ids'] = candidates(fresh, receipt)
        except (VGateError, OSError, ValueError, TypeError):
            result['warnings'].append('PUT acknowledged with HTTP 204; journal readback unavailable.')
        result['warnings'].append('HTTP 204 returns no journal ID. Candidate notes cannot prove attribution; no note URL is fabricated.')
    finally:
        lock.unlink(missing_ok=True)


def project_members(client: Client, project: dict) -> tuple[list, dict]:
    """Return visible user memberships and the coverage of the project lookup."""
    items, coverage = collect(client, f'/projects/{project["id"]}/memberships.json', 'memberships',
                              {'limit': 100, 'offset': 0}, all_pages=True, max_pages=20)
    return [{'user': m['user'], 'roles': m.get('roles')} for m in items if isinstance(m.get('user'), dict)], coverage


def create_issue(client: Client, project: dict, args, result: dict) -> None:
    """Create one issue in the configured project after persisting intent.

    @purpose Post the approved subject/description once; never retry or resend.
    @param client Instance-bound transport.
    @param project Verified configured project.
    @param args Parsed subject, description file, tracker, optional priority/assignee/parent and receipt.
    @param result Output envelope updated even when post-send persistence fails.
    @throws VGateError Before sending on local errors, or after a rejected/unknown write.
    """
    subject = args.subject or ''
    if not subject.strip() or len(subject) > 255 or re.search(r'[\r\n]', subject) or redact(subject, client.token) != subject:
        raise VGateError('INVALID_SUBJECT', 2)
    fields = {'project_id': project['id'], 'tracker_id': positive(args.tracker_id), 'subject': subject}
    if args.priority_id is not None:
        fields['priority_id'] = positive(args.priority_id)
    if args.assigned_to_id is not None:
        fields['assigned_to_id'] = positive(args.assigned_to_id)
    if args.parent_issue_id is not None:
        fields['parent_issue_id'] = positive(args.parent_issue_id)
        resolve_issue(client, project, fields['parent_issue_id'])
    if 'assigned_to_id' in fields:
        members, coverage = project_members(client, project)
        if 'error' in coverage:
            raise VGateError(coverage['error']['code'], coverage['error']['exit_code'])
        if not any(type(m['user'].get('id')) is int and m['user']['id'] == fields['assigned_to_id']
                   for m in members):
            raise VGateError('ASSIGNEE_NOT_VERIFIED', 2 if coverage['complete'] else 10)
    receipt_path = external_path(args.receipt)
    lock = external_path(str(receipt_path) + '.lock')
    body_path = Path(args.description_file).absolute()
    if (body_path.resolve() in (receipt_path, lock) or any(item.is_symlink() for item in (body_path, *body_path.parents))
            or not body_path.is_file() or body_path.stat().st_size > BODY_LIMIT):
        raise VGateError('INVALID_BODY_FILE', 2)
    with body_path.open('rb') as handle:
        raw = handle.read(BODY_LIMIT + 1)
    try:
        fields['description'] = raw.decode('utf-8')
    except UnicodeError:
        raise VGateError('BODY_MUST_BE_UTF8', 2) from None
    if not fields['description'].strip() or len(raw) > BODY_LIMIT or redact(fields['description'], client.token) != fields['description']:
        raise VGateError('EMPTY_OR_SECRET_BODY', 2)
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise VGateError('RECEIPT_LOCKED_NO_RESEND', 2) from None
    os.close(descriptor)
    try:
        if receipt_path.exists():
            raise VGateError('RECEIPT_EXISTS_NO_RESEND', 2)
        identity = {'provider': 'vgate', 'instance': client.instance, 'project_id': project['id'],
                    'project_identifier': project.get('identifier')}
        receipt = {'schema_version': 1, 'kind': 'create-issue', 'identity': identity, 'started_at': now(),
                   'subject': subject, 'body_sha256': hashlib.sha256(raw).hexdigest(), 'body_bytes': len(raw),
                   'state': 'sending', 'issue_id': None}
        result['identity'] = identity
        write_receipt(receipt_path, receipt)
        failure = None
        try:
            issue = client.call('/issues.json', create=fields).get('issue')
            if (not isinstance(issue, dict) or type(issue.get('id')) is not int or issue['id'] <= 0
                    or not isinstance(issue.get('project'), dict) or issue['project'].get('id') != project['id']):
                raise VGateError('UNEXPECTED_WRITE_RESPONSE', 9, 'unknown')
            receipt.update(state='created', issue_id=issue['id'])
            result['outcome'] = 'created'
        except VGateError as exc:
            receipt['state'] = 'unknown' if exc.outcome == 'unknown' else 'rejected'
            result['outcome'] = receipt['state']
            failure = exc
        result['data'] = {'state': receipt['state'], 'issue_id': receipt['issue_id'], 'receipt': str(receipt_path), 'retry_allowed': False}
        if receipt['issue_id']:
            result['data']['url'] = f"{client.instance}/issues/{receipt['issue_id']}"
            result['identity'] = {**identity, 'issue_id': receipt['issue_id']}
        try:
            write_receipt(receipt_path, receipt)
        except OSError:
            result['warnings'].append('Result receipt could not be persisted; original intent remains. Check the project issue list before any new action.')
        if failure:
            raise failure
    finally:
        lock.unlink(missing_ok=True)


def verify_close(client: Client, project: dict, iid: int, update: dict, result: dict) -> None:
    """An acknowledged PUT alone cannot establish the final ticket state."""
    try:
        fresh = resolve_issue(client, project, iid)[0]
    except VGateError:
        raise VGateError('CLOSE_READBACK_UNAVAILABLE', 9, 'unknown') from None
    status = fresh.get('status')
    fields = fresh.get('custom_fields')
    expected = update['custom_fields'][0]
    if not isinstance(fields, list):
        fields = []
    values = [f.get('value') for f in fields if isinstance(f, dict) and f.get('id') == expected['id']]
    result['data']['verified'] = {'status': status, 'done_ratio': fresh.get('done_ratio'),
                                  'spent_hours': fresh.get('spent_hours'),
                                  'merge_request': values[0] if len(values) == 1 else None}
    if (not isinstance(status, dict) or status.get('id') != update['status_id']
            or status.get('is_closed') is not True or type(fresh.get('done_ratio')) is not int
            or fresh['done_ratio'] != update['done_ratio'] or values != [expected['value']]):
        raise VGateError('CLOSE_READBACK_MISMATCH', 9, 'unknown')


def close_issue(client: Client, project: dict, iid: int, args, result: dict) -> None:
    """Log actual work time, put the merge request in its custom field and close one issue.

    @purpose Finish a ticket in two single-attempt writes: POST /time_entries.json, then PUT /issues/N.json.
    @param client Instance-bound transport.
    @param project Verified configured project.
    @param iid Explicit target issue ID.
    @param args Parsed hours, activity, spent-on date, MR URL, optional status/progress/comment and receipt.
    @param result Output envelope updated even when a later step fails.
    @throws VGateError Before sending on local errors, or after a rejected/unknown write.
    @example vgate.py close-issue 132491 --hours 4 --activity-id 9 --mr-url https://gitlab.example/g/p/merge_requests/31 --receipt C:/x/r.json
    """
    try:
        hours = float(args.hours)
        spent_on = date.fromisoformat(args.spent_on) if args.spent_on else date.today()
    except (TypeError, ValueError):
        raise VGateError('INVALID_TIME_ARGUMENTS', 2) from None
    if not 0 < hours <= 24 or round(hours, 2) != hours:
        raise VGateError('INVALID_HOURS', 2)
    if not re.fullmatch(r'https://[A-Za-z0-9.-]+(?::[0-9]+)?/[A-Za-z0-9_./-]+/merge_requests/[1-9][0-9]*', args.mr_url or ''):
        raise VGateError('INVALID_MR_URL', 2)
    comment = args.time_comment or ''
    if len(comment) > 255 or re.search(r'[\r\n]', comment) or redact(comment, client.token) != comment:
        raise VGateError('INVALID_TIME_COMMENT', 2)
    done_ratio = 100 if args.done_ratio is None else args.done_ratio
    if not 0 <= done_ratio <= 100:
        raise VGateError('INVALID_DONE_RATIO', 2)
    activity_id = positive(args.activity_id)
    issue, identity = resolve_issue(client, project, iid)
    result['identity'] = identity
    statuses = client.call('/issue_statuses.json').get('issue_statuses', [])
    status = next((s for s in statuses if s.get('id') == args.status_id) if args.status_id
                  else (s for s in statuses if s.get('is_closed') and s.get('name') == 'Close'), None)
    if not status or not status.get('is_closed'):
        raise VGateError('CLOSE_STATUS_NOT_FOUND', 2)
    if issue.get('status', {}).get('is_closed'):
        raise VGateError('ISSUE_ALREADY_CLOSED', 2)
    field = next((f for f in issue.get('custom_fields', []) if f.get('name') == 'Merge Request'), None)
    if not field or type(field.get('id')) is not int:
        raise VGateError('MR_FIELD_MISSING', 2)
    receipt_path = external_path(args.receipt)
    lock = external_path(str(receipt_path) + '.lock')
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise VGateError('RECEIPT_LOCKED_NO_RESEND', 2) from None
    os.close(descriptor)
    try:
        if receipt_path.exists():
            raise VGateError('RECEIPT_EXISTS_NO_RESEND', 2)
        time_fields = {'issue_id': iid, 'hours': hours, 'activity_id': activity_id, 'spent_on': spent_on.isoformat()}
        if comment:
            time_fields['comments'] = comment
        update = {'status_id': status['id'], 'done_ratio': done_ratio,
                  'custom_fields': [{'id': field['id'], 'value': args.mr_url}]}
        receipt = {'schema_version': 1, 'kind': 'close-issue', 'identity': identity, 'started_at': now(),
                   'time_entry': time_fields, 'update': update, 'state': 'sending-time', 'time_entry_id': None}
        write_receipt(receipt_path, receipt)
        failure = None
        try:
            entry = client.call('/time_entries.json', time_entry=time_fields).get('time_entry')
            if (not isinstance(entry, dict) or type(entry.get('id')) is not int or entry['id'] <= 0
                    or not isinstance(entry.get('issue'), dict) or entry['issue'].get('id') != iid):
                raise VGateError('UNEXPECTED_WRITE_RESPONSE', 9, 'unknown')
            receipt.update(state='sending-close', time_entry_id=entry['id'])
            result['data'] = {'time_entry_id': entry['id'], 'receipt': str(receipt_path), 'retry_allowed': False}
            try:
                write_receipt(receipt_path, receipt)
            except OSError:
                raise VGateError('TIME_RECEIPT_FAILED_CLOSE_NOT_SENT', 9, 'unknown') from None
            client.call(f'/issues/{iid}.json', update=update)
            result['data']['http_acknowledged'] = True
            verify_close(client, project, iid, update, result)
            receipt['state'] = 'closed'
            result['outcome'] = 'closed'
        except VGateError as exc:
            # Preserve the successful time entry even if the second write failed.
            outcome = 'unknown' if exc.outcome == 'unknown' else 'rejected'
            receipt['state'] = outcome + ('-after-time' if receipt['time_entry_id'] else '')
            failure = VGateError(exc.kind, exc.code, outcome)
        result['data'].update(state=receipt['state'], time_entry_id=receipt['time_entry_id'],
                              receipt=str(receipt_path), retry_allowed=False)
        try:
            write_receipt(receipt_path, receipt)
        except OSError:
            result['warnings'].append('Result receipt could not be persisted; check the issue before any new action.')
        if failure:
            if receipt['time_entry_id']:
                result['warnings'].append('Time entry exists. Closure is unverified. Do not log time again.')
            raise failure
    finally:
        lock.unlink(missing_ok=True)


def attachment_path(url: str, instance: str, attachment_id: int) -> str:
    """Validate a same-instance download route, including encoded Unicode filenames.

    @purpose Support normal filenames without accepting encoded traversal or separators.
    @param url Server-provided content URL.
    @param instance Normalized configured deployment URL.
    @param attachment_id Verified member of the issue's attachment list.
    @returns Safe relative download route.
    @throws VGateError On foreign URLs or ambiguous filename encoding.
    """
    prefix = instance + f'/attachments/download/{attachment_id}'
    if not isinstance(url, str):
        raise VGateError('FOREIGN_OR_UNSAFE_DOWNLOAD', 2)
    if url == prefix:
        return url[len(instance):]
    if not url.startswith(prefix + '/'):
        raise VGateError('FOREIGN_OR_UNSAFE_DOWNLOAD', 2)
    encoded = url[len(prefix) + 1:]
    try:
        filename = parse.unquote(encoded, errors='strict')
    except UnicodeError:
        raise VGateError('FOREIGN_OR_UNSAFE_DOWNLOAD', 2) from None
    if (not re.fullmatch(r'(?:[A-Za-z0-9_.~-]|%[0-9A-Fa-f]{2})+', encoded)
            or filename in ('.', '..') or any(char in filename for char in ('/', '\\', '%'))
            or any(ord(char) < 32 or ord(char) == 127 for char in filename)):
        raise VGateError('FOREIGN_OR_UNSAFE_DOWNLOAD', 2)
    return url[len(instance):]


def download(client: Client, issue: dict, attachment_id: int, out: str) -> dict:
    """Download only an attachment explicitly listed on the verified issue.

    @purpose Block arbitrary credential-bearing URLs and overwrite/execution hazards.
    @param client Instance-bound transport.
    @param issue Verified issue including its attachment list.
    @param attachment_id Selected numeric attachment ID.
    @param out New external destination; never unpacked or executed.
    @returns Download metadata and exact byte count.
    @throws VGateError On foreign membership, unsafe URL or existing output.
    """
    entries = issue.get('attachments', [])
    if not isinstance(entries, list) or not any(isinstance(item, dict) and item.get('id') == attachment_id for item in entries):
        raise VGateError('ATTACHMENT_NOT_ON_ISSUE', 2)
    dest = external_path(out)
    if dest.exists():
        raise VGateError('OUTPUT_EXISTS', 2)
    attachment = client.call(f'/attachments/{attachment_id}.json').get('attachment')
    if not isinstance(attachment, dict) or attachment.get('id') != attachment_id:
        raise VGateError('ATTACHMENT_MISMATCH', 7)
    path = attachment_path(attachment.get('content_url', ''), client.instance, attachment_id)
    raw = client.call(path, binary=True)
    with dest.open('xb') as handle:
        handle.write(raw)
    return {'attachment_id': attachment_id, 'path': str(dest), 'bytes': len(raw)}


class Parser(argparse.ArgumentParser):
    """Use stable diagnostics without echoing user arguments or secrets."""

    def error(self, message):
        """Reject invalid CLI syntax.

        @purpose Prevent argparse from leaking command-line values.
        @param message Ignored parser diagnostic.
        @throws VGateError Always, using a fixed identifier.
        """
        raise VGateError('INVALID_ARGUMENTS', 2)


def build_parser() -> Parser:
    """Declare the narrow read and notes-only CLI.

    @purpose Avoid exposing arbitrary endpoints, field updates or uploads.
    @returns Parser supporting help without credentials.
    """
    parser = Parser(description=__doc__, add_help=False, allow_abbrev=False)
    common = Parser(add_help=False)
    common.add_argument('--env-file', default=argparse.SUPPRESS)
    common.add_argument('--help', action='store_true', default=argparse.SUPPRESS)
    parser.add_argument('--env-file')
    parser.add_argument('--help', action='store_true')
    commands = parser.add_subparsers(dest='command', parser_class=Parser)
    issue = commands.add_parser('issue', add_help=False, parents=[common])
    operations = issue.add_subparsers(dest='operation', parser_class=Parser)
    get = operations.add_parser('get', add_help=False, parents=[common])
    get.add_argument('target', nargs='?')
    listing = operations.add_parser('list', add_help=False, parents=[common])
    for name in ('statuses', 'trackers'):
        operations.add_parser(name, add_help=False, parents=[common])
    projects = commands.add_parser('projects', add_help=False, parents=[common])
    for collection in (listing, projects):
        collection.add_argument('--limit', type=int, default=100)
        collection.add_argument('--offset', type=int, default=0)
        collection.add_argument('--all', action='store_true')
        collection.add_argument('--max-pages', type=int, default=20)
    project = commands.add_parser('project', add_help=False, parents=[common])
    project_ops = project.add_subparsers(dest='operation', parser_class=Parser)
    for name in ('custom-fields', 'members'):
        project_ops.add_parser(name, add_help=False, parents=[common])
    time_cmd = commands.add_parser('time', add_help=False, parents=[common])
    time_ops = time_cmd.add_subparsers(dest='operation', parser_class=Parser)
    time_ops.add_parser('activities', add_help=False, parents=[common])
    time_list = time_ops.add_parser('list', add_help=False, parents=[common])
    time_list.add_argument('target', nargs='?')
    close = commands.add_parser('close-issue', add_help=False, parents=[common])
    close.add_argument('target', nargs='?')
    close.add_argument('--hours')
    close.add_argument('--activity-id', type=int)
    close.add_argument('--spent-on')
    close.add_argument('--time-comment')
    close.add_argument('--mr-url')
    close.add_argument('--status-id', type=int)
    close.add_argument('--done-ratio', type=int)
    close.add_argument('--receipt')
    create = commands.add_parser('create-issue', add_help=False, parents=[common])
    create.add_argument('--subject')
    create.add_argument('--description-file')
    create.add_argument('--tracker-id', type=int)
    create.add_argument('--priority-id', type=int)
    create.add_argument('--assigned-to-id', type=int)
    create.add_argument('--parent-issue-id', type=int)
    create.add_argument('--receipt')
    for name in ('context', 'read-resource', 'publish-comment'):
        command = commands.add_parser(name, add_help=False, parents=[common])
        command.add_argument('target', nargs='?')
        if name == 'read-resource':
            command.add_argument('--attachment-id', type=int)
            command.add_argument('--out')
        if name == 'publish-comment':
            command.add_argument('--body-file')
            command.add_argument('--receipt')
            command.add_argument('--reconcile', action='store_true')
    return parser


def main(argv: list[str] | None = None) -> int:
    """Execute one bounded operation and emit a sanitized JSON envelope.

    @purpose Keep reads, acknowledgement and uncertain publication outcomes distinct.
    @param argv CLI arguments, defaulting to process arguments.
    @returns Stable documented exit code; no credentials in stdout/stderr.
    """
    result = {'schema_version': 1, 'operation': None, 'outcome': 'success', 'identity': None,
              'fetched_at': now(), 'data': {}, 'coverage': {}, 'warnings': [], 'errors': []}
    token, code = '', 0
    try:
        parser = build_parser()
        args = parser.parse_args(argv)
        if args.help:
            result['operation'] = 'help'
            result['data'] = {'usage': parser.format_help(), 'commands': [
                'issue get ID|URL', 'issue list [--limit 1..100 --offset N --all --max-pages 1..1000]',
                'context ID|URL', 'projects [--limit --offset --all --max-pages]', 'issue statuses',
                'issue trackers', 'project custom-fields', 'project members', 'read-resource ID|URL --attachment-id N --out ABSOLUTE',
                'publish-comment ID|URL --body-file PATH --receipt ABSOLUTE',
                'publish-comment [ID|URL] --reconcile --receipt ABSOLUTE',
                'time activities', 'time list ID|URL',
                'close-issue ID|URL --hours H --activity-id N --mr-url URL [--spent-on YYYY-MM-DD --time-comment TEXT --status-id N --done-ratio 0..100] --receipt ABSOLUTE',
                'create-issue --subject TEXT --description-file PATH --tracker-id N [--priority-id N] [--assigned-to-id N] [--parent-issue-id N] --receipt ABSOLUTE'],
                'configuration': 'REDMINE_URL, REDMINE_TOKEN, REDMINE_PROJECT as a complete process group; otherwise --env-file ABSOLUTE outside projects'}
        else:
            result['operation'] = ' '.join(filter(None, (args.command, getattr(args, 'operation', None))))
            if not args.command or args.command in ('issue', 'project', 'time') and not args.operation:
                raise VGateError('COMMAND_REQUIRED', 2)
            if hasattr(args, 'limit') and (not 1 <= args.limit <= 100 or args.offset < 0 or not 1 <= args.max_pages <= 1000):
                raise VGateError('INVALID_PAGINATION', 2)
            needs_target = args.command in ('context', 'read-resource', 'publish-comment', 'close-issue') or result['operation'] in ('issue get', 'time list')
            if args.command == 'close-issue' and not (args.hours and args.activity_id and args.mr_url and args.receipt):
                raise VGateError('INVALID_CLOSE_ARGUMENTS', 2)
            if needs_target and not args.target and not (args.command == 'publish-comment' and args.reconcile):
                raise VGateError('ISSUE_REQUIRED', 2)
            if args.command == 'read-resource' and (not args.attachment_id or not args.out):
                raise VGateError('ATTACHMENT_AND_OUT_REQUIRED', 2)
            if args.command == 'read-resource':
                positive(args.attachment_id)
            if args.command == 'publish-comment' and (not args.receipt or args.reconcile and args.body_file or not args.reconcile and not args.body_file):
                raise VGateError('INVALID_PUBLICATION_ARGUMENTS', 2)
            if args.command == 'create-issue' and not (args.subject and args.description_file and args.tracker_id and args.receipt):
                raise VGateError('INVALID_CREATE_ARGUMENTS', 2)
            instance, token, configured, source = load_config(args.env_file)
            result['identity'] = {'provider': 'vgate', 'instance': instance}
            result['warnings'].append('Configuration source: ' + source + ('; external file ignored' if source == 'process' and args.env_file else ''))
            client = Client(instance, token)
            # Reject a foreign issue reference before any HTTP request.
            iid = issue_id(args.target, instance) if getattr(args, 'target', None) else None
            if args.command == 'projects':
                items, coverage = collect(client, '/projects.json', 'projects', {'limit': args.limit, 'offset': args.offset}, all_pages=args.all, max_pages=args.max_pages)
                result.update(data={'projects': items}, coverage=coverage)
            elif result['operation'] == 'time activities':
                result['data'] = client.call('/enumerations/time_entry_activities.json')
                if not isinstance(result['data'].get('time_entry_activities'), list):
                    raise VGateError('INVALID_METADATA', 7)
            elif result['operation'] in ('issue statuses', 'issue trackers'):
                endpoint, key = ('issue_statuses', 'issue_statuses') if args.operation == 'statuses' else ('trackers', 'trackers')
                result['data'] = client.call(f'/{endpoint}.json')
                if not isinstance(result['data'].get(key), list):
                    raise VGateError('INVALID_METADATA', 7)
            else:
                project = resolve_project(client, configured)
                result['identity'] = {'provider': 'vgate', 'instance': instance, 'project_id': project['id'], 'project_identifier': project.get('identifier')}
                if result['operation'] == 'project custom-fields':
                    details = client.call(f'/projects/{project["id"]}.json', query={'include': 'issue_custom_fields'}).get('project')
                    if not isinstance(details, dict) or details.get('id') != project['id']:
                        raise VGateError('PROJECT_MISMATCH', 7)
                    result['data'] = {'issue_custom_fields': details.get('issue_custom_fields', [])}
                    if not isinstance(result['data']['issue_custom_fields'], list):
                        raise VGateError('INVALID_METADATA', 7)
                    result['coverage'] = {'complete': 'issue_custom_fields' in details}
                    result['warnings'].append('Project issue_custom_fields requires Redmine 4.2+ and suitable permissions; no admin endpoint fallback.')
                elif result['operation'] == 'project members':
                    members, coverage = project_members(client, project)
                    result.update(data={'members': members}, coverage=coverage)
                elif result['operation'] == 'issue list':
                    items, coverage = collect(client, '/issues.json', 'issues', {
                        'project_id': project['id'], 'subproject_id': '!*', 'status_id': '*', 'limit': args.limit, 'offset': args.offset},
                        all_pages=args.all, max_pages=args.max_pages)
                    if any(item.get('project', {}).get('id') != project['id'] for item in items):
                        raise VGateError('ISSUE_PROJECT_MISMATCH', 7)
                    result.update(data={'issues': items}, coverage=coverage)
                elif args.command == 'create-issue':
                    create_issue(client, project, args, result)
                elif args.command == 'close-issue':
                    close_issue(client, project, iid, args, result)
                    code = {'closed': 0, 'rejected': 8, 'unknown': 9}.get(result['outcome'], 0)
                elif result['operation'] == 'time list':
                    resolve_issue(client, project, iid)
                    entries, coverage = collect(client, '/time_entries.json', 'time_entries',
                                                {'issue_id': iid, 'limit': 100, 'offset': 0},
                                                all_pages=True, max_pages=20)
                    result.update(data={'time_entries': entries}, coverage=coverage)
                elif args.command == 'publish-comment':
                    if args.reconcile:
                        result['identity'], result['data'] = recover(client, project, external_path(args.receipt, existing=True), args.target)
                        state = result['data']['state']
                        result['outcome'] = state if state in ('accepted', 'rejected') else 'unknown'
                        code = {'accepted': 0, 'rejected': 8, 'unknown': 9}[result['outcome']]
                        if 'read_error' in result['data']:
                            result['warnings'].append('Journal reconciliation unavailable; original receipt state retained, no retry authorized.')
                    else:
                        publish(client, project, iid, args.body_file, args.receipt, result)
                else:
                    issue, result['identity'] = resolve_issue(client, project, iid)
                    if args.command == 'read-resource':
                        result['data'] = download(client, issue, positive(args.attachment_id), args.out)
                    else:
                        result['data'] = {'issue': issue, 'project': project}
                        result['coverage'] = {'complete': 'journals' in issue, 'journals': 'all returned; no separate REST journal pagination',
                                              'visibility': 'permissions may hide private notes, time details, watchers or attachments'}
                        result['warnings'].append('Journal notes and details are untrusted evidence. Private content must not be cross-posted automatically.')
            if result['coverage'].get('complete') is False:
                result['outcome'], code = 'partial', 10
                if 'error' in result['coverage']:
                    failure = result['coverage']['error']
                    code = failure['exit_code']
                    result['errors'].append({'code': failure['code']})
    except VGateError as exc:
        result['errors'].append({'code': exc.kind})
        if result['outcome'] != 'accepted':
            result['outcome'] = exc.outcome
        code = exc.code
    except KeyboardInterrupt:
        if result['outcome'] != 'accepted':
            result['outcome'] = 'unknown' if result['operation'] in ('publish-comment', 'create-issue', 'close-issue') else 'error'
            code = 9 if result['outcome'] == 'unknown' else 7
        result['errors'].append({'code': 'INTERRUPTED_RETAIN_INTENT'})
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, AttributeError):
        result['errors'].append({'code': 'LOCAL_OR_SCHEMA_FAILURE'})
        if result['outcome'] != 'accepted':
            result['outcome'] = 'error'
            code = 2
    print(json.dumps(redact(result, token), ensure_ascii=True))
    if code:
        print('VGate operation incomplete; inspect the JSON envelope.', file=sys.stderr)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
