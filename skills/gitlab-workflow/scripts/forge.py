#!/usr/bin/env python3
"""Frontend forge CLI: explicit drafts and journaled GitHub/GitLab writes."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True

import forge_transport as _transport
from forge_transport import ForgeError, Provider, git, redact, resolve_repository
from forge_drafts import (
    collect_local_context, read_local_source, prepare_comment as _prepare_comment,
    prepare_inline_comments as _prepare_inline_comments, prepare_pr as _prepare_pr,
    prepare_thread_action as _prepare_thread_action, prepare_review as _prepare_review, validate_draft,
)

OPERATIONS = (
    'inspect-repository', 'collect-review-context', 'list-discussions',
    'prepare-comment', 'prepare-inline-comments', 'publish-comment',
    'publish-inline-comments', 'prepare-pr', 'create-pr',
    'read-review-source',
    'prepare-thread-action', 'publish-reply', 'resolve-discussion', 'prepare-review', 'publish-review',
)
MUTATIONS = ('publish-comment', 'publish-inline-comments', 'create-pr', 'publish-reply', 'resolve-discussion', 'publish-review')
__all__ = (
    'inspect_repository', 'collect_review_context', 'list_discussions',
    'prepare_comment', 'prepare_inline_comments', 'publish_comment',
    'publish_inline_comments', 'prepare_pr', 'create_pr',
    'read_review_source',
    'prepare_thread_action', 'publish_reply', 'resolve_discussion', 'prepare_review', 'publish_review',
)


def read_json(path):
    """Read a required UTF-8 JSON object.

    @purpose Reject damaged inputs without silently replacing journal state.
    @param path Explicit input filename.
    @returns Decoded object.
    @throws ForgeError When the file cannot be read or is not a JSON object.
    """
    try:
        value = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError, TypeError):
        raise ForgeError('INVALID_FILE', 'Expected a readable UTF-8 JSON file.', 2)
    if not isinstance(value, dict):
        raise ForgeError('INVALID_FILE', 'Expected a JSON object.', 2)
    return value


def safe_artifact_path(path, cwd):
    """Resolve a destination outside Git source or within an ignored directory.

    @purpose Keep drafts, journal data and lock companions out of tracked source.
    @param path Explicit user-supplied artifact path.
    @param cwd Project directory used to resolve relative paths.
    @returns Absolute resolved path.
    @throws ForgeError When the destination belongs to nonignored project source.
    """
    candidate = Path(path)
    candidate = (cwd / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
    root = git(['rev-parse', '--show-toplevel'], cwd, check=False).strip()
    if root:
        try:
            relative = candidate.relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            relative = None
        if relative is not None:
            tracked = git(['ls-files', '--', relative], Path(root)).strip()
            ignored = git(['check-ignore', '--', relative], Path(root), check=False).strip()
            if tracked or not ignored:
                raise ForgeError('UNSAFE_ARTIFACT_PATH', 'Use an ignored artifact directory or a path outside the Git worktree.', 2)
    if candidate.exists() and not candidate.is_file():
        raise ForgeError('INVALID_FILE', 'Artifact path is not a file.', 2)
    return candidate


def atomic_json(path, value):
    """Persist JSON using a flushed temporary file and atomic replacement.

    @purpose Store intent before POST and preserve the previous receipt on failure.
    @param path Validated destination path.
    @param value JSON-compatible state without credentials.
    @throws OSError When persistence fails; callers decide whether a write is unknown.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix=path.name + '.', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def identity(repository):
    """Return the fields that identify the credential destination and repository.

    @purpose Compare prepared and resolved repositories before making requests.
    @param repository Canonical repository dictionary.
    @returns Identity tuple.
    """
    return tuple((repository or {}).get(key) for key in ('provider', 'host', 'path', 'api_base'))


def validate_revision(expected, actual):
    """Compare every revision component that was part of the reviewed snapshot.

    @purpose Stop writes when base, head or GitLab diff version changed.
    @param expected Revision stored in the prepared draft.
    @param actual Fresh remote revision.
    @throws ForgeError For missing or changed revision fields.
    """
    for key in ('base_sha', 'head_sha', 'start_sha', 'diff_version', 'source_branch', 'target_branch', 'source_repository', 'target_repository'):
        if key in expected and expected[key] != actual.get(key):
            raise ForgeError('STALE_REVISION', 'Remote revision changed; collect and review a fresh context.', 5)


def preflight(provider, draft):
    """Check the current request or source/target branches before each mutation.

    @purpose Preserve reviewed revisions and prevent duplicate or unpublished PRs.
    @param provider Resolved provider client.
    @param draft Validated immutable draft.
    @throws ForgeError On duplicate, source/target drift or a closed request.
    """
    if draft['operation'] == 'create-pr':
        revision = draft['revision']
        actual = {'head_sha': provider.branch_sha(revision['source_branch']),
                  'base_sha': provider.branch_sha(revision['target_branch'])}
        validate_revision({key: revision[key] for key in ('head_sha', 'base_sha')}, actual)
        duplicates = provider.find_requests(revision['source_branch'], revision['target_branch'])
        if duplicates:
            raise ForgeError('DUPLICATE_REQUEST', 'A request already exists for this source and target.', 5)
    else:
        actual = provider.request_metadata(draft['request']['number'])
        validate_revision(draft['revision'], actual)
        if actual.get('state') in ('closed', 'merged'):
            raise ForgeError('REQUEST_CLOSED', 'The request is no longer open.', 5)
        if draft['operation'] in ('publish-reply', 'resolve-discussion'):
            expected = draft['items'][0]['payload']['target']
            state = provider.thread_state(draft['request']['number'], expected['id'])
            if any(state.get(key) != value for key, value in expected.items()):
                raise ForgeError('STALE_THREAD', 'Thread body, identity or state changed; evaluate feedback again.', 5)
            if draft['operation'] == 'resolve-discussion' and (not state.get('resolvable') or state.get('can_resolve') is False):
                raise ForgeError('PERMISSION_DENIED', 'Thread cannot be resolved by this account.', 3)
            if draft['operation'] == 'publish-reply' and not state.get('can_reply'):
                raise ForgeError('PERMISSION_DENIED', 'Thread cannot receive a reply.', 3)
        if draft['operation'] == 'publish-review':
            actor = provider.current_user()
            reviews = provider.list_discussions(draft['request']['number'])['items']
            if any(item.get('kind') == 'review' and item.get('state') == 'PENDING' and str(item.get('author_id')) == str(actor) for item in reviews):
                raise ForgeError('PENDING_REVIEW', 'An existing pending review belongs to this account; preserve it.', 5)


def remote_items(provider, draft):
    """Read all candidate remote records used to reconcile an interrupted write.

    @purpose Refuse inference from incomplete discussion coverage or lookup errors.
    @param provider Provider client.
    @param draft Prepared operation.
    @returns Complete list of normalized records.
    @throws ForgeError For incomplete reads.
    """
    if draft['operation'] == 'create-pr':
        revision = draft['revision']
        return provider.find_requests(revision['source_branch'], revision['target_branch'])
    if draft['operation'] == 'resolve-discussion':
        state = provider.thread_state(draft['request']['number'], draft['items'][0]['payload']['target']['id'])
        return [{**state, 'remote_id': state['id'], 'url': draft['request']['url'], 'kind': 'thread'}]
    result = provider.list_discussions(draft['request']['number'])
    if result['coverage']['status'] != 'complete':
        raise ForgeError('UNKNOWN_OUTCOME', 'Reconciliation requires complete discussion coverage.', 9)
    if draft['operation'] == 'publish-review':
        for record in result['items']:
            if record.get('kind') == 'review' and record.get('body') == draft['items'][0]['body']:
                record['comments'] = provider.review_comments(draft['request']['number'], record['remote_id'])
    return result['items']


def matches_remote(record, item, draft, author_id):
    """Compare identity, author, exact marked body and provider position.

    @purpose Confirm an earlier POST only with matching remote evidence.
    @param record Normalized provider record.
    @param item Prepared item including its visible operation marker.
    @param draft Operation and revision.
    @param author_id Authenticated remote identity.
    @returns Whether the remote record proves this exact item was posted.
    """
    if draft['operation'] == 'resolve-discussion':
        target = item['payload']['target']
        return (record.get('id') == target['id'] and record.get('resolved') is True
                and record.get('root_comment_id') == target['root_comment_id']
                and record.get('root_body_hash') == target['root_body_hash'])
    if str(record.get('author_id')) != str(author_id) or record.get('body') != item['body']:
        return False
    payload = item['payload']
    if draft['operation'] == 'create-pr':
        revision = draft['revision']
        return (record.get('title') == payload['title']
                and all(record.get(key) == revision[key] for key in ('source_branch', 'target_branch', 'head_sha'))
                and record.get('source_repository') == record.get('target_repository'))
    if draft['operation'] == 'publish-comment':
        return record.get('kind') == 'general' and not record.get('reply_to')
    if draft['operation'] == 'publish-reply':
        target = payload['target']
        return (record.get('reply_to') == target['root_comment_id'] and
                (draft['provider'] == 'github' or record.get('discussion_id') == target['id']))
    if draft['operation'] == 'publish-review':
        comments = record.get('comments', [])
        expected = payload['comments']
        return (record.get('kind') == 'review' and record.get('state') == 'COMMENTED'
                and record.get('revision', {}).get('head_sha') == payload['commit_id']
                and len(comments) == len(expected)
                and all(sum(contains_position(actual, comment) for actual in comments) == 1 for comment in expected))
    position = record.get('position') or {}
    if not isinstance(position, dict):
        return False
    if draft['provider'] == 'github':
        keys = ('commit_id', 'path', 'line', 'side', 'start_line', 'start_side')
        return record.get('kind') == 'inline' and not record.get('reply_to') and all(position.get(key) == payload.get(key) for key in keys)
    expected = payload.get('position')
    return (record.get('kind') == 'inline' and not record.get('reply_to')
            and isinstance(expected, dict) and contains_position(position, expected))


def contains_position(actual, expected):
    """Match all prepared position fields while allowing provider response metadata.

    @purpose Tolerate GitLab's extra nullable line-range fields without losing evidence.
    @param actual Remote JSON position value.
    @param expected Prepared JSON position value.
    @returns Whether every expected field matches recursively.
    """
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(key in actual and contains_position(actual[key], value) for key, value in expected.items())
    return actual == expected


def reconcile_operation(provider, draft, receipt, author_id):
    """Reconcile confirmed and ambiguous journal entries without repeating POST.

    @purpose Recover timeouts and interrupted processes using remote evidence.
    @param provider Resolved provider.
    @param draft Immutable operation.
    @param receipt Existing journal, updated in memory on confirmation.
    @param author_id Authenticated remote user ID.
    @returns Whether every previously attempted item can be confirmed.
    @throws ForgeError When remote reads fail.
    """
    attempted = [entry for entry in receipt['items'] if entry['outcome'] in ('confirmed', 'unknown', 'intent')]
    if not attempted:
        return True
    records = remote_items(provider, draft)
    for entry in attempted:
        item = next(item for item in draft['items'] if item['item_id'] == entry['item_id'])
        if str(entry.get('author_id')) != str(author_id):
            entry.update(outcome='unknown', error={'code': 'UNKNOWN_OUTCOME', 'message': 'Resume requires the original authenticated author.'})
            return False
        matches = [record for record in records if matches_remote(record, item, draft, author_id)
                   and (not entry.get('remote_id') or str(record['remote_id']) == str(entry['remote_id']))]
        if len(matches) != 1:
            entry['outcome'] = 'unknown'
            entry['error'] = {'code': 'UNKNOWN_OUTCOME', 'message': 'No unique remote evidence; do not retry this item.'}
            return False
        entry.update(outcome='confirmed', remote_id=matches[0]['remote_id'], url=matches[0].get('url'))
        entry.pop('error', None)
    return True


def post_item(provider, draft, item):
    """Publish exactly one already prepared provider payload.

    @purpose Keep create, general and inline endpoints distinct with no fallback.
    @param provider Authenticated provider.
    @param draft Validated operation.
    @param item One item; the payload is passed unchanged.
    @returns Remote response object.
    @throws ForgeError For HTTP failures, including unknown outcomes.
    """
    base = provider.project_path
    if draft['operation'] == 'resolve-discussion':
        return provider.resolve_thread(draft['request']['number'], item['payload']['target']['id'])
    if draft['operation'] == 'publish-reply':
        target, number = item['payload']['target'], draft['request']['number']
        endpoint = (f'/pulls/{number}/comments/{target["root_comment_id"]}/replies' if draft['provider'] == 'github'
                    else f'/merge_requests/{number}/discussions/{target["id"]}/notes')
        return provider._post(base + endpoint, {'body': item['body']})
    if draft['operation'] == 'publish-review':
        return provider._post(base + f'/pulls/{draft["request"]["number"]}/reviews', item['payload'])
    if draft['operation'] == 'create-pr':
        endpoint = '/pulls' if draft['provider'] == 'github' else '/merge_requests'
    else:
        number = draft['request']['number']
        if draft['provider'] == 'github':
            endpoint = f'/issues/{number}/comments' if draft['operation'] == 'publish-comment' else f'/pulls/{number}/comments'
        else:
            kind = 'notes' if draft['operation'] == 'publish-comment' else 'discussions'
            endpoint = f'/merge_requests/{number}/{kind}'
    return provider._post(base + endpoint, item['payload'])


def result_record(response, draft):
    """Extract only IDs and URLs needed for receipts from a mutation response.

    @purpose Avoid storing unnecessary provider response data or secrets.
    @param response Provider JSON response.
    @param draft Operation for GitLab discussion/PR response normalization.
    @returns Receipt result fields.
    @throws ForgeError When a successful response does not identify its artifact.
    """
    if not isinstance(response, dict):
        raise ForgeError('UNKNOWN_OUTCOME', 'Mutation response did not identify its artifact.', 9)
    note = response
    if draft['provider'] == 'gitlab' and draft['operation'] == 'publish-inline-comments':
        notes = response.get('notes', [])
        note = notes[0] if isinstance(notes, list) and len(notes) == 1 else {}
    if not note.get('id'):
        raise ForgeError('UNKNOWN_OUTCOME', 'Mutation response did not contain a remote ID.', 9)
    result = {'remote_id': note['id'], 'url': note.get('html_url') or note.get('web_url')}
    if draft['operation'] == 'publish-review':
        if note.get('state', '').upper() != 'COMMENTED' or note.get('commit_id') != draft['revision']['head_sha']:
            raise ForgeError('UNKNOWN_OUTCOME', 'Review submission state or revision was not confirmed.', 9)
        result['state_verified'] = 'COMMENTED'
    if draft['operation'] == 'resolve-discussion':
        if note.get('resolved') is not True:
            raise ForgeError('UNKNOWN_OUTCOME', 'Thread resolution was not confirmed.', 9)
        return {**result, 'url': draft['request']['url'], 'state_verified': 'resolved'}
    if draft['operation'] == 'create-pr':
        result['number'] = note.get('number') or note.get('iid')
        result['head'] = draft['revision']['head_sha']
    if not result['url'] and draft.get('request'):
        anchor = 'note_' if draft['provider'] == 'gitlab' else 'discussion_r'
        result['url'] = draft['request']['url'] + '#' + anchor + str(note['id'])
    return result


def operation_paths(draft):
    """Choose one local registry entry for an operation, independent of draft copies.

    @purpose Serialize concurrent processes and bind a receipt to the operation ID.
    @param draft Validated draft with canonical repository identity and UUID.
    @returns Claim and lock paths in the user's persistent temporary registry.
    """
    key = hashlib.sha256(json.dumps(identity(draft['repository'])).encode('utf-8')).hexdigest()
    directory = Path(tempfile.gettempdir()) / 'frontend-forge-operations' / key
    return directory / (draft['operation_id'] + '.claim'), directory / (draft['operation_id'] + '.lock')


def publish(provider, draft, receipt_path, input_path, cwd, resume=False):
    """Journal and serialize an operation, safely resuming only proven outcomes.

    @purpose Bound ambiguous writes and retain results even if lock cleanup fails.
    @param provider Authenticated provider client.
    @param draft Prepared, validated immutable draft.
    @param receipt_path Explicit destination outside source.
    @param input_path Explicit persisted draft path outside tracked source.
    @param cwd Project directory.
    @param resume Whether an existing operation may be reconciled.
    @returns (data, exit_code, warnings) for the CLI envelope.
    @throws ForgeError For malformed state, concurrent operations or failed preflight.
    """
    validate_draft(draft)
    receipt_path = safe_artifact_path(receipt_path, cwd)
    input_path = safe_artifact_path(input_path, cwd)
    if receipt_path == input_path:
        raise ForgeError('INVALID_FILE', 'Receipt and draft must be separate files.', 2)
    claim_path, lock_path = operation_paths(draft)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ForgeError('OPERATION_LOCKED', 'Operation is locked; verify the owner process before recovering the lock.', 5)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as lock:
            lock.write(str(os.getpid()))
        claim = {'operation_id': draft['operation_id'], 'payload_hash': draft['payload_hash'], 'receipt': str(receipt_path)}
        if claim_path.exists():
            try:
                stored_claim = read_json(claim_path)
            except ForgeError:
                raise ForgeError('UNKNOWN_OUTCOME', 'Operation claim is damaged; recover the original state before retrying.', 9) from None
            if stored_claim != claim:
                raise ForgeError('RECEIPT_CONFLICT', 'Operation claim does not match this draft and receipt.', 9)
            if not resume or not receipt_path.exists():
                raise ForgeError('UNKNOWN_OUTCOME', 'An operation was already claimed. Resume with its original intact receipt.', 9)
        elif resume or receipt_path.exists():
            raise ForgeError('RECEIPT_CONFLICT', 'Resume requires the original operation claim and receipt.', 9)
        else:
            atomic_json(claim_path, claim)
        if resume:
            try:
                receipt = read_json(receipt_path)
            except ForgeError:
                raise ForgeError('UNKNOWN_OUTCOME', 'Receipt is damaged; recover the original state before retrying.', 9) from None
            expected_ids = [item['item_id'] for item in draft['items']]
            entries = receipt.get('items')
            valid_entries = (isinstance(entries, list) and all(isinstance(entry, dict) for entry in entries)
                             and [entry.get('item_id') for entry in entries] == expected_ids
                             and all(entry.get('outcome') in ('not_attempted', 'intent', 'confirmed', 'unknown', 'failed') for entry in entries))
            if (receipt.get('operation_id') != draft['operation_id'] or receipt.get('payload_hash') != draft['payload_hash']
                    or receipt.get('repository') != draft['repository'] or receipt.get('revision') != draft['revision'] or not valid_entries):
                raise ForgeError('RECEIPT_CONFLICT', 'Receipt is damaged or does not match this operation.', 9)
        else:
            receipt = {'schema_version': 1, 'operation_id': draft['operation_id'], 'payload_hash': draft['payload_hash'],
                       'repository': draft['repository'], 'revision': draft['revision'],
                       'items': [{'item_id': item['item_id'], 'outcome': 'not_attempted', 'remote_id': None, 'url': None} for item in draft['items']]}
            atomic_json(receipt_path, receipt)
        try:
            author_id = provider.current_user()
        except ForgeError as error:
            return read_failure_result(receipt, error)
        if author_id is None:
            raise ForgeError('AUTH_IDENTITY_MISSING', 'Authenticated user identity could not be verified.', 3)
        if any(entry['outcome'] == 'not_attempted' for entry in receipt['items']):
            # A remote marker survives local journal loss. Never restart that write.
            try:
                records = remote_items(provider, draft)
            except ForgeError as error:
                return read_failure_result(receipt, error)
            recovered = False
            for entry in receipt['items']:
                marker = '<!-- fe-forge:' + draft['operation_id'] + ':' + entry['item_id'] + ' -->'
                item = next(item for item in draft['items'] if item['item_id'] == entry['item_id'])
                duplicate = any(marker in str(record.get('body', '')) or (draft.get('exact_body') and matches_remote(record, item, draft, author_id)) for record in records)
                if entry['outcome'] == 'not_attempted' and duplicate:
                    entry.update(outcome='unknown', author_id=author_id,
                                 error={'code': 'UNKNOWN_OUTCOME', 'message': 'Operation marker exists remotely; reconcile this item before proceeding.'})
                    recovered = True
            if recovered:
                try:
                    atomic_json(receipt_path, receipt)
                except OSError:
                    pass
                return operation_result(receipt, 9, [{'code': 'UNKNOWN_OUTCOME', 'message': 'Operation marker already exists remotely; restore the original receipt before proceeding.'}])
        if resume:
            try:
                reconciled = reconcile_operation(provider, draft, receipt, author_id)
            except ForgeError as error:
                return read_failure_result(receipt, error)
            if draft['operation'] == 'resolve-discussion':
                for entry in receipt['items']:
                    if entry['outcome'] == 'confirmed':
                        entry['state_verified'] = 'resolved; original actor may be unknown'
            try:
                atomic_json(receipt_path, receipt)
            except OSError:
                return operation_result(receipt, 9, [{'code': 'RECEIPT_WRITE_FAILED', 'message': 'Could not persist reconciled state.'}])
            if not reconciled:
                return operation_result(receipt, 9)
        for item, entry in zip(draft['items'], receipt['items']):
            if entry['outcome'] == 'confirmed':
                continue
            if entry['outcome'] == 'failed':
                return operation_result(receipt, 8 if any(e['outcome'] == 'confirmed' for e in receipt['items']) else 2)
            try:
                preflight(provider, draft)
            except ForgeError as error:
                entry['error'] = {'code': error.code, 'message': error.message}
                try:
                    atomic_json(receipt_path, receipt)
                except OSError:
                    return operation_result(receipt, 9)
                code = 8 if any(e['outcome'] == 'confirmed' for e in receipt['items']) else error.exit_code
                return operation_result(receipt, code)
            entry['outcome'] = 'intent'
            entry['author_id'] = author_id
            entry.pop('error', None)
            try:
                atomic_json(receipt_path, receipt)
            except OSError:
                entry['outcome'] = 'not_attempted'
                entry['error'] = {'code': 'RECEIPT_WRITE_FAILED', 'message': 'Intent could not be persisted; this item was not sent.'}
                return operation_result(receipt, 8 if any(e['outcome'] == 'confirmed' for e in receipt['items']) else 2)
            try:
                response = post_item(provider, draft, item)
                entry.update(result_record(response, draft), outcome='confirmed')
                entry.pop('error', None)
            except ForgeError as error:
                entry.update(outcome='unknown' if error.exit_code == 9 else 'failed', error={'code': error.code, 'message': error.message})
                try:
                    atomic_json(receipt_path, receipt)
                except OSError:
                    entry['outcome'] = 'unknown'
                code = 9 if entry['outcome'] == 'unknown' else (8 if any(e['outcome'] == 'confirmed' for e in receipt['items']) else error.exit_code)
                return operation_result(receipt, code)
            except Exception:
                entry.update(outcome='unknown', error={'code': 'UNKNOWN_OUTCOME', 'message': 'Interrupted or unexpected mutation response; reconcile before proceeding.'})
                try:
                    atomic_json(receipt_path, receipt)
                except OSError:
                    pass
                return operation_result(receipt, 9)
            try:
                atomic_json(receipt_path, receipt)
            except OSError:
                entry['outcome'] = 'unknown'
                return operation_result(receipt, 9, [{'code': 'RECEIPT_WRITE_FAILED', 'message': 'POST completed but receipt persistence failed; resume to reconcile.'}])
        warnings = []
        try:
            if draft['operation'] == 'create-pr':
                actual = {'head_sha': provider.branch_sha(draft['revision']['source_branch']),
                          'base_sha': provider.branch_sha(draft['revision']['target_branch'])}
                validate_revision({key: draft['revision'][key] for key in ('base_sha', 'head_sha')}, actual)
            else:
                validate_revision(draft['revision'], provider.request_metadata(draft['request']['number']))
        except ForgeError as error:
            warnings.append({'code': error.code, 'message': 'Artifacts were created, but final revision verification failed; review again.'})
            return operation_result(receipt, 8, warnings)
        return operation_result(receipt, 0, warnings)
    finally:
        try:
            lock_path.unlink(missing_ok=True)
        except OSError:
            try:
                if sys.stderr is not None:
                    print('LOCK_CLEANUP_FAILED: operation lock remains; verify its owner and '
                          'reconcile the receipt before manual cleanup.', file=sys.stderr)
            except (OSError, ValueError):
                pass  # Cleanup diagnostics must not replace the publication result or primary error.


def operation_result(receipt, code, warnings=None):
    """Summarize retained IDs and every item still requiring attention.

    @purpose Expose partial and unknown outcomes without concealing successful writes.
    @param receipt Current in-memory journal.
    @param code Contract exit code.
    @param warnings Optional safe diagnostic objects.
    @returns Data, exit code and warnings tuple.
    """
    items = [dict(item, outcome='unknown') if item['outcome'] == 'intent' else item for item in receipt['items']]
    return ({'operation_id': receipt['operation_id'], 'items': items,
             'remaining_items': [item['item_id'] for item in receipt['items'] if item['outcome'] != 'confirmed']}, code, warnings or [])


def read_failure_result(receipt, error):
    """Retain journal-backed IDs when a subsequent read cannot complete.

    @purpose Avoid losing confirmed artifacts or hiding an earlier ambiguous write.
    @param receipt Existing per-item outcomes.
    @param error Safe provider error that stopped authentication or reconciliation.
    @returns Data, exit code and diagnostics with unknown taking priority.
    """
    outcomes = {item['outcome'] for item in receipt['items']}
    code = 9 if outcomes & {'intent', 'unknown'} else 8 if 'confirmed' in outcomes else error.exit_code
    return operation_result(receipt, code, [{'code': error.code, 'message': error.message}])


def inspect_repository(args, repo, cwd):
    """Inspect the selected identity, optionally verifying it through its forge CLI.

    @purpose Verify saved login before optional remote repository inspection.
    @param args Validated options, including explicit verify_remote.
    @param repo Canonical repository identity.
    @param cwd Selected project directory.
    @returns Data, exit code and warnings.
    @throws ForgeError On missing CLI/login or failed remote identity verification.
    """
    data = {'identity': repo, 'conflicts': [],
            'capabilities': {'local': True, 'remote': repo['host'] in ('github.com', 'gitlab.com') or (
                repo['provider'] == 'gitlab' and repo['host'] in _transport.self_hosted_gitlab_hosts())}}
    if args.verify_remote:
        client = Provider(repo, cwd=cwd)
        client.current_user()
        client.inspect_repository()
        data['verified_remote'] = True
    return data, 0, []


def collect_review_context(args, repo, cwd):
    """Collect exactly one local or remote review snapshot.

    @purpose Give reviewers coherent context and verify saved login for remote reads.
    @param args Review mode, base and optional untracked scope.
    @param repo Canonical repository and optional request identity.
    @param cwd Selected project directory.
    @returns Context data, exit code and warnings.
    @throws ForgeError For missing request/login, unavailable CLI, invalid refs or stale collection.
    """
    if args.mode == 'request':
        if not repo.get('request'):
            raise ForgeError('INVALID_ARGUMENT', '--request is required.', 2)
        client = Provider(repo, cwd=cwd)
        client.current_user()
        data = client.enrich_context(client.collect_request_context(repo['request']['number']))
    elif args.mode == 'remote-ref':
        client = Provider(repo, cwd=cwd)
        client.current_user()
        data = client.collect_ref_context(args.base, args.head)
    else:
        data = collect_local_context(args.mode, repo, cwd, base=args.base, scope=args.scope,
                                     head=getattr(args, 'head', None) or 'HEAD',
                                     commit=getattr(args, 'commit', None), parent=getattr(args, 'parent', None))
    return data, 0, []


def read_review_source(args, repo, cwd):
    """Read source from the collected snapshot rather than the current checkout.

    @purpose Bind full files and callers to reviewed revisions.
    @param args Context input, path/side or list-tree selector.
    @param repo Optional selected remote identity. @param cwd Local repository directory.
    @returns Source evidence, exit code and warnings.
    @throws ForgeError On mismatched identity, unavailable source or drift.
    """
    if not args.input_file:
        raise ForgeError('INVALID_ARGUMENT', 'Source reading requires --input-file context.')
    context = read_json(cwd / args.input_file)
    context = context.get('data', context)
    if context.get('local_repository'):
        return read_local_source(context, cwd, args.path, args.side, args.list_tree), 0, []
    if identity(repo) != identity(context.get('repository')):
        raise ForgeError('CONFIG_CONFLICT', 'Source context and requested repository differ.')
    client = Provider(repo, cwd=cwd)
    client.current_user()
    return client.read_source(context, args.path, args.side, args.list_tree), 0, []


def list_discussions(args, repo, cwd):
    """Read comments and replies for the resolved request.

    @purpose Verify saved login before reading feedback through the fixed operation.
    @param args Validated command options.
    @param repo Canonical repository with request identity.
    @param cwd Selected project directory.
    @returns Discussion data, exit code and warnings.
    @throws ForgeError For missing request/login, unavailable CLI or incomplete provider reads.
    """
    if not repo.get('request'):
        raise ForgeError('INVALID_ARGUMENT', '--request is required.', 2)
    client = Provider(repo, cwd=cwd)
    client.current_user()
    before = client.request_metadata(repo['request']['number'])
    data = client.list_discussions(repo['request']['number'], include_threads=True)
    data['request'] = repo['request']
    data['repository'] = repo
    data['revision'] = client.request_metadata(repo['request']['number'])
    if before != data['revision']:
        raise ForgeError('STALE_REVISION', 'Request changed while reading feedback.', 5)
    return data, 0, []


def _preparation_input(args, cwd):
    """Read the explicit structured input and optional Markdown/template files.

    @purpose Share file handling across the three preparation operations.
    @param args Input, body and template paths.
    @param cwd Directory used for relative path resolution.
    @returns Structured content and optional absolute template path.
    @throws ForgeError For absent or invalid structured input.
    """
    if not args.input_file:
        raise ForgeError('INVALID_ARGUMENT', '--input-file is required.', 2)
    structured = read_json(cwd / args.input_file)
    if args.body_file:
        structured['template_body'] = (cwd / args.body_file).read_bytes().decode('utf-8-sig')
    return structured, str(cwd / args.template) if args.template else None


def _review_input(args, repo, cwd):
    """Bind structured review content to the explicitly selected repository/request.

    @purpose Share identity checks between general and inline draft preparation.
    @param args Input/body/template options.
    @param repo Canonical selected identity.
    @param cwd Selected project directory.
    @returns Context, structured input and optional template path.
    @throws ForgeError When context is absent or conflicts with the selected target.
    """
    structured, template = _preparation_input(args, cwd)
    context = structured.get('context')
    if not isinstance(context, dict):
        raise ForgeError('INVALID_ARGUMENT', 'Input requires context and structured review/findings.', 2)
    if identity(context.get('repository', {})) != identity(repo):
        raise ForgeError('CONFIG_CONFLICT', 'Context and repository identities differ.', 2)
    if repo and repo.get('request') and context.get('request') != repo['request']:
        raise ForgeError('CONFIG_CONFLICT', 'Context request differs from the explicitly selected request.', 2)
    return context, structured, template


def prepare_comment(args, repo, cwd):
    """Prepare a general review comment without contacting the hosting provider.

    @purpose Expose structured review rendering as one offline operation.
    @param args Explicit review/body/template input paths.
    @param repo Canonical selected identity.
    @param cwd Selected project directory.
    @returns Sealed comment draft, exit code and warnings.
    @throws ForgeError For conflicting context or invalid review content.
    """
    context, structured, template = _review_input(args, repo, cwd)
    review = structured.get('review', structured)
    if args.body_file and isinstance(review, dict):
        review['exact_body' if args.exact_body else 'template_body'] = structured['template_body']
    return _prepare_comment(context, review, template=template, cwd=None if context.get('mode') == 'request' else cwd), 0, []


def prepare_inline_comments(args, repo, cwd):
    """Prepare inline feedback at verified positions in a collected request diff.

    @purpose Expose exact-line drafts without any remote pending-review mutation.
    @param args Explicit findings/template input paths.
    @param repo Canonical selected identity.
    @param cwd Selected project directory.
    @returns Sealed inline draft, exit code and warnings.
    @throws ForgeError For conflicting identity, incomplete diff or invalid positions.
    """
    context, structured, template = _review_input(args, repo, cwd)
    return _prepare_inline_comments(context, structured.get('findings'), template=template, cwd=None), 0, []


def prepare_thread_action(args, repo, cwd):
    """Prepare one action from a collected thread, without provider writes.

    @purpose Keep reply and resolution authorization separate.
    @param args Context/thread/action/body input. @param repo Selected target. @param cwd Input directory.
    @returns Sealed draft and status. @throws ForgeError On invalid context or target.
    """
    context, structured, _ = _review_input(args, repo, cwd)
    feedback = structured.get('feedback', {})
    if identity(feedback.get('repository')) != identity(repo) or feedback.get('request') != context.get('request'):
        raise ForgeError('CONFIG_CONFLICT', 'Feedback snapshot must belong to this request.')
    validate_revision(context['revision'], feedback.get('revision', {}))
    threads = [thread for thread in feedback.get('threads', []) if thread.get('id') == structured.get('thread_id')]
    if len(threads) != 1:
        raise ForgeError('INVALID_INPUT', 'Select exactly one collected thread_id.')
    body = structured.get('template_body') if args.body_file else structured.get('body')
    return _prepare_thread_action(context, threads[0], args.action, body, args.exact_body), 0, []


def prepare_review(args, repo, cwd):
    """Prepare a COMMENT review using the existing summary and inline contracts.

    @purpose Keep review submission distinct from individual comment publication.
    @param args Structured review/findings input. @param repo Target identity. @param cwd Input directory.
    @returns Sealed COMMENT draft and status. @throws ForgeError For invalid or unsupported inputs.
    """
    context, structured, template = _review_input(args, repo, cwd)
    return _prepare_review(context, structured.get('review'), structured.get('findings', []), template, None), 0, []


def publish_reply(args, repo, cwd):
    """Publish an explicitly prepared reply.

    @purpose Prevent replying through a general comment fallback.
    @param args Draft/receipt. @param repo Target. @param cwd Input directory.
    @returns Journaled result. @throws ForgeError For invalid/stale targets or uncertain writes.
    """
    return _publish_command(args, repo, cwd, 'publish-reply')


def resolve_discussion(args, repo, cwd):
    """Resolve an explicitly prepared discussion.

    @purpose Require a separate operation from fixing or replying.
    @param args Draft/receipt. @param repo Target. @param cwd Input directory.
    @returns Journaled state. @throws ForgeError For invalid/stale targets or uncertain writes.
    """
    return _publish_command(args, repo, cwd, 'resolve-discussion')


def publish_review(args, repo, cwd):
    """Submit an explicitly prepared COMMENT review.

    @purpose Exclude approval and request-changes events from comment authorization.
    @param args Draft/receipt. @param repo Target. @param cwd Input directory.
    @returns Journaled review result. @throws ForgeError For conflicting drafts or uncertain writes.
    """
    return _publish_command(args, repo, cwd, 'publish-review')


def prepare_pr(args, repo, cwd):
    """Prepare a PR/MR from explicit committed source and target branches.

    @purpose Prepare a description offline or verify saved login before remote preflight.
    @param args Source/base and structured description; optional verify_remote.
    @param repo Canonical repository identity.
    @param cwd Selected project directory.
    @returns Sealed request draft, exit code and optional read-only preflight warning.
    @throws ForgeError For invalid content/refs, missing CLI/login or remote preflight failure.
    """
    if not args.source or not args.base:
        raise ForgeError('INVALID_ARGUMENT', '--source and --base are required.', 2)
    structured, template = _preparation_input(args, cwd)
    data = _prepare_pr(repo, structured, cwd, args.source, args.base, template=template)
    warnings = []
    if args.verify_remote:
        client = Provider(repo, cwd=cwd)
        client.current_user()
        preflight(client, data)
        warnings.append({'code': 'REMOTE_PREFLIGHT', 'message': 'Remote source, target and duplicate checks passed; create will check them again.'})
    return data, 0, warnings


def _publish_command(args, repo, cwd, operation):
    """Bind an operation-specific entrypoint to a validated draft and journal.

    @purpose Reuse mutation guards without exposing arbitrary CLI/API execution.
    @param args Explicit draft/receipt paths and resume choice.
    @param repo Resolved repository and optional requested target.
    @param cwd Selected project directory.
    @param operation Fixed mutation selected by its public function.
    @returns Results with request/revision, exit code and warnings.
    @throws ForgeError For missing artifacts or any operation/identity conflict.
    """
    if args.output:
        raise ForgeError('INVALID_ARGUMENT', 'Mutation results are stdout plus the receipt; do not use --output.', 2)
    if not args.input_file or not args.receipt:
        raise ForgeError('INVALID_ARGUMENT', 'Publishing requires --input-file and --receipt.', 2)
    draft = read_json(cwd / args.input_file)
    if 'data' in draft and 'operation_id' not in draft:
        draft = draft['data']
    validate_draft(draft)
    if operation != 'create-pr' and not draft.get('request'):
        raise ForgeError('REQUEST_REQUIRED', 'Collect a remote request context before publishing a local review.', 2)
    if draft['operation'] != operation or identity(draft['repository']) != identity(repo):
        raise ForgeError('CONFIG_CONFLICT', 'Draft operation or repository differs from the resolved command.', 2)
    if repo.get('request') and draft.get('request') != repo['request']:
        raise ForgeError('CONFIG_CONFLICT', 'Draft request differs from the requested target.', 2)
    try:
        data, code, warnings = publish(Provider(repo, cwd=cwd), draft, args.receipt, args.input_file, cwd, args.resume)
    except Exception as error:
        error.draft_context = {'request': draft.get('request'), 'revision': draft['revision']}
        raise
    data.update(request=draft.get('request'), revision=draft['revision'])
    return data, code, warnings


def publish_comment(args, repo, cwd):
    """Publish one prepared general comment with its durable receipt.

    @purpose Expose only the general-comment mutation through a fixed function.
    @param args Draft/receipt paths and resume option.
    @param repo Canonical target identity.
    @param cwd Selected project directory.
    @returns Per-item results, exit code and warnings.
    @throws ForgeError If the draft is not for this operation or fails validation.
    """
    return _publish_command(args, repo, cwd, 'publish-comment')


def publish_inline_comments(args, repo, cwd):
    """Publish a prepared inline batch while preserving revision and receipt guards.

    @purpose Expose only inline-comment writes through a fixed function.
    @param args Draft/receipt paths and resume option.
    @param repo Canonical target identity.
    @param cwd Selected project directory.
    @returns Per-item results, exit code and warnings.
    @throws ForgeError If the draft is not for this operation or fails validation.
    """
    return _publish_command(args, repo, cwd, 'publish-inline-comments')


def create_pr(args, repo, cwd):
    """Create one prepared PR/MR without committing, pushing or editing an existing one.

    @purpose Expose only request creation through a fixed journaled function.
    @param args Draft/receipt paths and resume option.
    @param repo Canonical target identity.
    @param cwd Selected project directory.
    @returns Created request result, exit code and warnings.
    @throws ForgeError If the draft is not for creation or fails validation.
    """
    return _publish_command(args, repo, cwd, 'create-pr')


COMMAND_HANDLERS = {
    'prepare-thread-action': prepare_thread_action,
    'prepare-review': prepare_review,
    'publish-reply': publish_reply,
    'resolve-discussion': resolve_discussion,
    'publish-review': publish_review,
    'read-review-source': read_review_source,
    'inspect-repository': inspect_repository,
    'collect-review-context': collect_review_context,
    'list-discussions': list_discussions,
    'prepare-comment': prepare_comment,
    'prepare-inline-comments': prepare_inline_comments,
    'publish-comment': publish_comment,
    'publish-inline-comments': publish_inline_comments,
    'prepare-pr': prepare_pr,
    'create-pr': create_pr,
}


class JsonParser(argparse.ArgumentParser):
    """Report invalid arguments through the JSON error contract."""

    def error(self, message):
        """Raise a typed parser error instead of writing non-JSON stdout.

        @purpose Keep CLI errors machine-readable.
        @param message Argparse's input diagnostic.
        @throws ForgeError Always, with invalid-input exit code.
        """
        raise ForgeError('INVALID_ARGUMENT', message, 2)


def parser():
    """Build the small shared command interface.

    @purpose Keep the fixed command contract while exposing only the installed provider choice.
    @returns Argument parser.
    """
    result = JsonParser(add_help=False)
    result.add_argument('operation', choices=OPERATIONS, nargs='?')
    for name in ('repository', 'request', 'input-file', 'body-file', 'output', 'receipt', 'base', 'source', 'template', 'head', 'commit', 'path'):
        result.add_argument('--' + name)
    providers = ('github', 'gitlab') if _transport.GENERATED_PROVIDER is None else (_transport.GENERATED_PROVIDER,)
    result.add_argument('--provider', choices=providers)
    result.add_argument('--cwd', default='.')
    result.add_argument('--remote', default='origin')
    result.add_argument('--mode', choices=('working-tree', 'staged', 'commit', 'branch', 'request', 'remote-ref'), default='working-tree')
    result.add_argument('--parent', type=int)
    result.add_argument('--side', choices=('base', 'head'), default='head')
    result.add_argument('--list-tree', action='store_true')
    result.add_argument('--exact-body', action='store_true')
    result.add_argument('--action', choices=('reply', 'resolve'))
    result.add_argument('--scope', action='append')
    for name in ('resume', 'verify-remote', 'help'):
        result.add_argument('--' + name, action='store_true')
    return result


def main(argv=None):
    """Execute one command and print one redacted JSON envelope.

    @purpose Dispatch only the fixed public functions and report journaled results.
    @param argv Optional command-line arguments for tests or embedding.
    @returns Contract exit code.
    """
    envelope = {'schema_version': 1, 'operation': None, 'status': 'error', 'provider': None,
                'repository': None, 'request': None, 'revision': None,
                'coverage': {'status': 'unknown', 'reasons': [], 'missing_files': []},
                'data': {}, 'warnings': [], 'errors': []}
    code = 0
    try:
        argument_parser = parser()
        args = argument_parser.parse_args(argv)
        envelope['operation'] = args.operation
        if args.help:
            envelope.update(status='success', data={'usage': argument_parser.format_help()})
        else:
            if not args.operation:
                raise ForgeError('INVALID_ARGUMENT', 'A command is required.', 2)
            if args.operation in MUTATIONS and args.output:
                raise ForgeError('INVALID_ARGUMENT', 'Mutation results are stdout plus the receipt; do not use --output.', 2)
            cwd = Path(args.cwd).resolve()
            if args.operation == 'collect-review-context':
                if args.mode not in ('commit',) and (args.commit or args.parent is not None):
                    raise ForgeError('INVALID_ARGUMENT', '--commit/--parent require commit mode.')
                if args.head and args.mode not in ('branch', 'remote-ref'):
                    raise ForgeError('INVALID_ARGUMENT', '--head requires branch or remote-ref mode.')
            local_source = args.operation in ('read-review-source', 'prepare-comment') and args.input_file and read_json(cwd / args.input_file)
            source_context = local_source.get('context', local_source.get('data', local_source)) if local_source else {}
            if source_context.get('local_repository') and source_context.get('repository') is None:
                repo = None
            else:
                repo = resolve_repository(args, cwd)
            envelope.update(provider=repo['provider'] if repo else None, repository=repo, request=repo.get('request') if repo else None)
            data, code, warnings = COMMAND_HANDLERS[args.operation](args, repo, cwd)
            envelope['warnings'].extend(warnings)
            if args.operation in MUTATIONS:
                envelope.update(request=data.pop('request'), revision=data.pop('revision'))
            envelope['data'] = data
            for key in ('coverage', 'revision', 'request'):
                if key in data:
                    envelope[key] = data[key]
            envelope['status'] = 'success' if code == 0 else 'unknown' if code == 9 else 'partial' if code == 8 else 'error'
            if code:
                envelope['errors'].extend(item['error'] for item in data.get('items', []) if 'error' in item)
            if args.output:
                output = safe_artifact_path(args.output, cwd)
                if output.exists():
                    raise ForgeError('OUTPUT_EXISTS', 'Use a new output filename; existing artifacts are preserved.', 2)
                if redact(data) != data:
                    raise ForgeError('SENSITIVE_OUTPUT', 'Output contains credential-like content; remove it before preparing an artifact.', 2)
                atomic_json(output, data)
    except ForgeError as error:
        code = error.exit_code
        envelope.update(getattr(error, 'draft_context', {}))
        envelope['status'] = 'unknown' if code == 9 else 'error'
        envelope['errors'].append({'code': error.code, 'message': error.message})
    except (OSError, UnicodeError) as error:
        code = 2
        envelope.update(getattr(error, 'draft_context', {}))
        envelope['status'] = 'error'
        envelope['errors'].append({'code': 'FILE_ERROR', 'message': 'A required file could not be read or persisted.'})
    except Exception as error:
        code = 1
        envelope.update(getattr(error, 'draft_context', {}))
        envelope['status'] = 'error'
        envelope['errors'].append({'code': 'INTERNAL_ERROR', 'message': 'Unexpected failure; no automatic mutation retry.'})
    print(json.dumps(redact(envelope), ensure_ascii=False))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
