import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILLS = Path(__file__).resolve().parents[2] / 'skills'
QA = SKILLS / 'qa-bug-report/scripts/validate_qa.py'
LINKS = SKILLS / 'using-superpowers/scripts/check_doc_links.py'


class QAReports(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / 'QA'
        self.bug = self.folder / 'BUG-001'
        (self.bug / 'images').mkdir(parents=True)
        self.index = self.folder / 'bug-report.md'
        self.detail = self.bug / 'README.md'
        self.save()

    def save(self, fixed='☐ Chưa', tested='☐ Chưa', result=''):
        row = f'| [BUG-001](./BUG-001/README.md) | FE | High | {fixed} | {tested} | Home | Crash |\n'
        self.index.write_text(row, encoding='utf8')
        self.detail.write_text(f"""# BUG-001 — Crash
- **Nhãn:** FE
- **Mức độ:** High
- **Màn hình:** Home
- **Đợt phát hiện:** 1
- **Đã fix:** {fixed}
- **Đã test:** {tested}
## Bước tái hiện
Click
## Thực tế
Crash
## Mong đợi
Open
## Tài liệu / Code liên quan
Home
## Evidence (Trước fix)
![before](./images/before.png)
## Kiểm chứng sau fix (Re-test)
{result}
""", encoding='utf8')
        (self.bug / 'images/before.png').write_bytes(b'evidence')

    def check(self, valid=True, links=False):
        args = [LINKS, self.root, self.folder] if links else [QA, self.folder]
        proc = subprocess.run([sys.executable, '-B', *args], capture_output=True)
        self.assertEqual(proc.returncode, 0 if valid else 1, proc.stderr or proc.stdout)
        self.assertEqual(bool(json.loads(proc.stdout)['errors']), not valid)

    def test_fix_pending_retest(self):
        self.check()
        self.save('☑ Đã fix')
        self.check()

    def from_templates(self, status='new', result='', index_status=None, date='2026-01-01', evidence='Chrome 143, build 12'):
        assets = SKILLS / 'qa-bug-report/assets'
        for dest, name in [(self.index, 'bug-report'), (self.detail, 'bug-detail')]:
            text = (assets / (name + '-template.md')).read_text(encoding='utf8')
            text = text.replace('<liên kết tới BUG-XXX>', '[BUG-001](./BUG-001/README.md)')
            text = text.replace('BUG-XXX', 'BUG-001').replace('<nhãn>', 'FE').replace('<mức độ>', 'High')
            if dest == self.index:
                self.assertIn('| Status |', text)
                text = text.replace('| new |', f'| {index_status or status} |')
            else:
                self.assertIn('**Status:** new', text)
                text = text.replace('**Status:** new', '**Status:** ' + status)
                if result:
                    text = text.replace('Ngày test lại:** —', 'Ngày test lại:** ' + date)
                    text = text.replace('Evidence sau fix:** —', 'Evidence sau fix:** ' + evidence)
                    text = text.replace('Kết quả:** —', 'Kết quả:** ' + result)
            dest.write_text(text, encoding='utf8')

    def test_report_from_templates(self):
        self.from_templates()
        self.check()
        self.check(links=True)

    def test_default_statuses(self):
        for status in ('new', 'fixed', 'testing', 'cancel'):
            with self.subTest(status=status):
                self.from_templates(status)
                self.check()

    def test_close_requires_pass(self):
        for result in ('', 'FAIL', 'BLOCKED', 'PASS'):
            with self.subTest(result=result):
                self.from_templates('close', result)
                self.check(result == 'PASS')

    def test_close_requires_real_date_and_evidence(self):
        for values in ({'date': '1'}, {'date': '2026-13-40'}, {'evidence': '—'}, {'evidence': 'TBD'}):
            with self.subTest(values=values):
                self.from_templates('close', 'PASS', **values)
                self.check(False)

    def test_failed_retest_reopens(self):
        self.from_templates('testing', 'FAIL')
        self.check(False)
        self.from_templates('new', 'FAIL')
        self.check()

    def test_status_mismatch(self):
        self.from_templates('testing', index_status='fixed')
        self.check(False)
        self.from_templates('closed', 'PASS')
        self.check(False)

    def test_mixed_detail_rejected(self):
        self.from_templates()
        text = self.detail.read_text(encoding='utf8')
        self.detail.write_text(text.replace('**Status:** new', '**Status:** new\n- **Đã fix:** ☐ Chưa'), encoding='utf8')
        self.check(False)

    def test_duplicate_index_or_missing_detail(self):
        self.index.write_text(self.index.read_text(encoding='utf8') * 2, encoding='utf8')
        self.check(False)
        self.save()
        self.detail.unlink()
        self.check(False)

    def test_mismatch(self):
        report = self.detail.read_text(encoding='utf8')
        for old, new in [('☐ Chưa', '☑ Đã fix'), ('BUG-001', 'BUG-002'), ('High', 'Low')]:
            self.detail.write_text(report.replace(old, new, 1), encoding='utf8')
            self.check(False)

    def test_retest_requires_fix_and_result(self):
        self.save(tested='☑ Đã test')
        self.check(False)
        self.save('☑ Đã fix', '☑ Đã test')
        self.check(False)
        self.save('☑ Đã fix', '☑ Đã test', '- **Ngày test lại:** 2026-01-01\n- **Kết quả:** PASS on browser\n![after](images/after.png)')
        (self.bug / 'images/after.png').write_bytes(b'after')
        self.check()

    def test_old_pass_does_not_override_failed_retest(self):
        self.save('☑ Đã fix', '☑ Đã test',
                  '- **Kết quả:** FAIL\n## Lịch sử\n- **Ngày test lại:** 2025-12-01\n- **Kết quả:** PASS')
        self.check(False)

    def test_missing_evidence(self):
        (self.bug / 'images/before.png').unlink()
        self.check(False)

    def test_parallel_allocation(self):
        cmd = [sys.executable, '-B', QA, self.folder, '--reserve']
        jobs = [subprocess.Popen(cmd, stdout=subprocess.PIPE) for _ in range(2)]
        ids = {json.loads(job.communicate()[0])['reserved'] for job in jobs}
        self.assertEqual(ids, {'BUG-002', 'BUG-003'})

    def test_local_links(self):
        (self.root / 'screen.md').write_text('# Màn hình\n', encoding='utf8')
        for target in ('../../screen.md#màn-hình', '../../screen.md#wrong', '../../missing.md', '../../../outside.md'):
            self.detail.write_text(f'[link]({target})', encoding='utf8')
            self.check(target.endswith('màn-hình'), links=True)
