"""Exercise the CLI, URL allowlist and real receipt files without network access."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'skills/vgate-workflow/scripts'))
import vgate


class VGateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.receipt = Path(tmp.name).resolve() / 'receipt.json'
        self.body = self.receipt.with_name('body')
        self.body.write_text('Details', encoding='utf-8')
        self.project = {'id': 1, 'identifier': 'demo'}
        self.mr = 'https://git.invalid/group/repo/-/merge_requests/3'
        self.closed = {'id': 5, 'is_closed': True, 'name': 'Close'}
        self.open_issue = {'id': 3, 'project': self.project, 'status': {'id': 1, 'is_closed': False},
                           'custom_fields': [{'id': 8, 'name': 'Merge Request', 'value': ''}]}
        self.fresh = dict(self.open_issue, status=self.closed, done_ratio=100,
                          custom_fields=[{'id': 8, 'name': 'Merge Request', 'value': self.mr}])
        self.parent_project = self.project
        self.writes = []
        self.offsets = []
        self.repeat_page = False
        self.reject_close = False

    def respond(self, req, timeout):
        url = urlsplit(req.full_url)
        path = url.path
        status = 200
        if req.data:
            self.writes.append((req.method, path, json.loads(req.data)))
        if path == '/projects/demo.json':
            data = {'project': self.project}
        elif path == '/issues/3.json' and req.method == 'PUT':
            if self.reject_close:
                raise HTTPError(req.full_url, 422, 'validation failed', {}, None)
            status, data = 204, {}
        elif path == '/issues/3.json':
            if self.writes and self.fresh is None:
                raise OSError('offline')
            data = {'issue': self.fresh if self.writes else self.open_issue}
        elif path == '/issue_statuses.json':
            data = {'issue_statuses': [self.closed]}
        elif path == '/time_entries.json' and req.method == 'POST':
            status, data = 201, {'time_entry': {'id': 10, 'issue': {'id': 3}}}
        elif path == '/time_entries.json':
            offset = int(parse_qs(url.query).get('offset', [0])[0])
            self.offsets.append(offset)
            start = 0 if self.repeat_page else offset
            data = {'offset': offset, 'limit': 100, 'total_count': 101,
                    'time_entries': [{'id': n + 1} for n in range(start, min(start + 100, 101))]}
        elif path == '/issues/99.json':
            data = {'issue': {'id': 99, 'project': self.parent_project}}
        elif path == '/projects/1/memberships.json':
            data = {'total_count': 1, 'limit': 100, 'offset': 0,
                    'memberships': [{'id': 42, 'user': {'id': 7}}]}
        elif path == '/issues.json' and req.method == 'POST':
            status, data = 201, {'issue': self.open_issue}
        else:
            self.fail(req.full_url)
        response = io.BytesIO(json.dumps(data).encode())
        response.status = status
        return response

    def cli(self, *args):
        output = io.StringIO()
        with patch.dict(os.environ, REDMINE_URL='https://tickets.invalid', REDMINE_PROJECT='demo',
                        REDMINE_TOKEN='dummy-test-key'), patch.object(vgate.request, 'build_opener') as opener, \
                redirect_stdout(output), redirect_stderr(io.StringIO()):
            opener.return_value.open.side_effect = self.respond
            code = vgate.main(list(args))
        return code, json.loads(output.getvalue())

    def close(self, *args):
        return self.cli('close-issue', '3', '--hours', '1', '--activity-id', '2',
                        '--mr-url', self.mr, '--receipt', str(self.receipt), *args)

    def test_verified_close_with_explicit_progress(self):
        self.fresh['done_ratio'] = 90
        code, result = self.close('--done-ratio', '90')
        self.assertEqual((code, result['outcome']), (0, 'closed'))
        self.assertEqual([w[0] for w in self.writes], ['POST', 'PUT'])

    def check_unverified(self):
        code, result = self.close()
        self.assertEqual((code, result['outcome']), (9, 'unknown'))
        self.assertEqual(result['data']['time_entry_id'], 10)
        self.assertFalse(result['data']['retry_allowed'])
        self.assertTrue(result['data']['http_acknowledged'])
        self.assertEqual(json.loads(self.receipt.read_text())['state'], 'unknown-after-time')
        self.assertEqual(len(self.writes), 2)

    def test_still_open(self):
        self.fresh['status'] = self.open_issue['status']
        self.check_unverified()

    def test_closed_flag_missing(self):
        self.fresh['status'] = {'id': 5}
        self.check_unverified()

    def test_close_rejected_after_time(self):
        self.reject_close = True
        code, result = self.close()
        self.assertEqual((code, result['outcome']), (8, 'rejected'))
        self.assertEqual(result['data']['state'], 'rejected-after-time')
        self.assertEqual(result['data']['time_entry_id'], 10)
        self.assertFalse(result['data']['retry_allowed'])
        self.assertEqual([w[0] for w in self.writes], ['POST', 'PUT'])

    def test_wrong_closed_status(self):
        self.fresh['status'] = dict(self.closed, id=6)
        self.check_unverified()

    def test_wrong_progress(self):
        self.fresh['done_ratio'] = 0
        self.check_unverified()

    def test_wrong_mr(self):
        self.fresh['custom_fields'][0]['value'] = ''
        self.check_unverified()

    def test_unavailable_readback(self):
        self.fresh = None
        self.check_unverified()

    def test_receipt_failure_after_time(self):
        save = vgate.write_receipt

        def fail_second(path, receipt):
            if receipt['state'] == 'sending-close':
                raise OSError('disk full')
            save(path, receipt)

        with patch.object(vgate, 'write_receipt', fail_second):
            code, result = self.close()
        self.assertEqual((code, result['outcome']), (9, 'unknown'))
        self.assertEqual(result['data']['time_entry_id'], 10)
        self.assertFalse(result['data']['retry_allowed'])
        self.assertNotEqual(self.close()[0], 0)
        self.assertEqual(len(self.writes), 1)

    def test_time_pages(self):
        code, result = self.cli('time', 'list', '3')
        self.assertEqual(code, 0)
        self.assertEqual(self.offsets, [0, 100])
        self.assertEqual(len(result['data']['time_entries']), 101)
        self.assertTrue(result['coverage']['complete'])

    def test_duplicate_page(self):
        self.repeat_page = True
        code, result = self.cli('time', 'list', '3')
        self.assertEqual((code, result['outcome']), (10, 'partial'))
        self.assertFalse(result['coverage']['complete'])

    def create(self, user='7'):
        return self.cli('create-issue', '--subject', 'Child', '--tracker-id', '1',
                        '--parent-issue-id', '99', '--assigned-to-id', user,
                        '--description-file', str(self.body), '--receipt', str(self.receipt))

    def test_foreign_parent(self):
        self.parent_project = {'id': 2}
        self.assertNotEqual(self.create()[0], 0)
        self.assertFalse(self.writes)

    def test_membership_id_is_not_user_id(self):
        self.assertNotEqual(self.create('42')[0], 0)
        self.assertFalse(self.writes)

    def test_child_with_member(self):
        code, result = self.create()
        self.assertEqual((code, result['outcome']), (0, 'created'))
        self.assertEqual(self.writes[0][2]['issue']['parent_issue_id'], 99)
        self.assertEqual(self.writes[0][2]['issue']['assigned_to_id'], 7)

    def test_create_without_optional_fields(self):
        code, result = self.cli('create-issue', '--subject', 'Task', '--tracker-id', '1',
                                '--description-file', str(self.body), '--receipt', str(self.receipt))
        self.assertEqual((code, result['outcome']), (0, 'created'))
        self.assertEqual(self.writes[0][2]['issue'], {
            'project_id': 1, 'subject': 'Task', 'tracker_id': 1, 'description': 'Details'})
