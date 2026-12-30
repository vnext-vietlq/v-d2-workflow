import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / 'skills/testcase-design'
CHECK = SKILL / 'scripts/validate_testcases.py'


def row(key='TC-001', method='UT', auto='Chưa viết', result='Untested', bug='—'):
    return f'| {key} | Tên | {method} | {auto} | — | 1. Mở<br>2. Nhập `a\\|b` | Đúng | {result} | {bug} | C.1 |\n'


class TestCaseDesign(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / 'docs/specs/testcases'
        self.folder.mkdir(parents=True)
        (self.root / 'login.test.ts').write_text("test('LOGIN TC-001'); test('LOGIN TC-004')", encoding='utf8')

    def check(self, rows, counts, error=None):
        template = (SKILL / 'assets/testcase-template.md').read_text(encoding='utf8')
        text = re.sub(r'^\| TC-001 .*\n', lambda _: rows, template, flags=re.M)
        for name, value in zip(('UT', 'PLAYWRIGHT', 'SCREEN', 'TOTAL', 'UNWRITTEN'), counts):
            text = text.replace('{{' + name + '_COUNT}}', str(value))
        text = re.sub(r'\{\{\w+\}\}', 'x', text)
        (self.folder / 'LOGIN.md').write_text(text, encoding='utf8')
        return self.run_check(error)

    def run_check(self, error=None):
        proc = subprocess.run([sys.executable, '-B', CHECK, self.root, self.folder], capture_output=True)
        data = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, int(bool(error)), data)
        if error:
            self.assertTrue(any(error in item for item in data['errors']), data)
        return data

    def test_reports_unwritten_and_pending_cases(self):
        rows = (row() + row('TC-002', 'Playwright') + row('TC-003', 'Màn hình', '—')
                + row('TC-004', auto='`login.test.ts`', result='Pass') + row('TC-005', result='Bỏ'))
        data = self.check(rows, (2, 1, 1, 4, 2))
        self.assertEqual(data['unwritten'], {'UT': ['LOGIN.md TC-001'], 'Playwright': ['LOGIN.md TC-002']})
        self.assertEqual(data['screen_pending'], ['LOGIN.md TC-003'])
        self.assertEqual(data['cases'], 5)

    def test_invalid_rows(self):
        cases = {
            'duplicate ID': (row() + row(), (2, 0, 0, 2, 2)),
            'invalid Cách test': (row(method='Manual'), (0, 0, 0, 1, 0)),
            'invalid Kết quả': (row(result='OK'), (1, 0, 0, 1, 1)),
            'without a written test': (row(result='Pass'), (1, 0, 0, 1, 1)),
            'test file not found': (row(auto='`missing.test.ts`'), (1, 0, 0, 1, 0)),
            'must be — for Màn hình': (row(method='Màn hình'), (0, 0, 1, 1, 0)),
            'Fail without BUG-NNN': (row(auto='`login.test.ts`', result='Fail'), (1, 0, 0, 1, 0)),
            'summary': (row(), (1, 0, 0, 1, 0)),
            'malformed row': ('| TC-001 | Tên | UT |\n', (0, 0, 0, 0, 0)),
            'no test cases': ('', (0, 0, 0, 0, 0)),
        }
        for error, (rows, counts) in cases.items():
            with self.subTest(error=error):
                self.check(rows, counts, error)

    def test_test_file_cannot_escape_the_project(self):
        self.check(row(auto='`../outside.test.ts`'), (1, 0, 0, 1, 0), 'test file not found')

    def test_test_file_must_name_the_case(self):
        for text in ('unrelated', "test('LOGIN TC-0011')", "test('SIGNUP TC-001')"):
            with self.subTest(text=text):
                (self.root / 'login.test.ts').write_text(text, encoding='utf8')
                self.check(row(auto='`login.test.ts`', result='Pass'), (1, 0, 0, 1, 0), 'does not name LOGIN TC-001')

    def test_filler_expectation(self):
        self.check(row().replace('| Đúng |', '| TBD |'), (1, 0, 0, 1, 1), 'Kết quả mong đợi has no content')

    def test_unfilled_template(self):
        text = (SKILL / 'assets/testcase-template.md').read_text(encoding='utf8')
        (self.folder / 'LOGIN.md').write_text(text, encoding='utf8')
        self.run_check('unfilled template placeholder')

    def test_empty_directory(self):
        self.run_check('no test case files')


if __name__ == '__main__':
    unittest.main()
