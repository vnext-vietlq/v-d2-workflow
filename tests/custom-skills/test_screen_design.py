"""CLI regression tests for the default screen format."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[2] / 'skills/screen-design'
SCRIPT = SKILL / 'scripts/validate_screen.py'
DOCUMENT = """# LOGIN — Sign in
## A. Identity
- SCREEN-ID: LOGIN
- Route: /login
- Figma: unavailable
## B. Access
Guests
## C. Sections
### C.0. Sign-in form
Email, password
## D. Flow
Submit credentials
## E. APIs
login
## F. Rules
Locked accounts cannot sign in
## G. Verification
Planned only
"""


class ScreenDesignTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, text=DOCUMENT, name='LOGIN.md'):
        (self.root / name).write_text(text, encoding='utf8')

    def validate(self, *args, error=None):
        result = subprocess.run([sys.executable, '-B', SCRIPT, self.root, *args], capture_output=True)
        self.assertEqual(result.returncode, int(bool(error)), result.stdout or result.stderr)
        report = json.loads(result.stdout)
        if error:
            self.assertIn(error, str(report['errors']))
        else:
            self.assertEqual(report['errors'], [])
        return report

    def test_empty_directory(self):
        self.write('README', 'README.md')
        self.validate(error='no screen')

    def test_read_only_and_missing_figma(self):
        self.write()
        self.write('Not a screen.', 'README.md')
        self.validate()
        self.assertEqual((self.root / 'LOGIN.md').read_text(encoding='utf8'), DOCUMENT)

    def test_duplicate_identity_and_mismatch(self):
        self.write()
        self.write(name='SIGN-IN.md')
        report = self.validate(error='duplicate')
        self.assertIn('mismatch', str(report['errors']))

    def test_unsafe_stem(self):
        self.write(DOCUMENT.replace('LOGIN', 'BAD NAME'), 'BAD NAME.md')
        self.validate(error='invalid')

    def test_fenced_example_cannot_supply_section(self):
        self.write(DOCUMENT.replace('## D. Flow', '```md\n## D. Flow\n```'))
        self.validate(error='A-G')

    def test_missing_business_section(self):
        self.write(DOCUMENT.replace('### C.0. Sign-in form', 'Form'))
        self.validate(error='C.n')

    def test_duplicate_section_numbers_are_ambiguous(self):
        self.write(DOCUMENT.replace('## D.', '### C.0. Reset password\nInstructions\n## D.'))
        self.validate(error='duplicate C.n')

    def test_empty_route_requires_explicit_status(self):
        self.write(DOCUMENT.replace('/login', ''))
        self.validate(error='route')

    def test_filled_template_with_route_table(self):
        template = (SKILL / 'assets/screen-design-template.md').read_text(encoding='utf8')
        template = template.replace('{{SCREEN_ID}}', 'LOGIN').replace('{{SCREEN_ROUTE}}', '/login')
        self.write(re.sub(r'\{\{SCREEN_\w+\}\}', 'Example', template))
        self.validate()

    def test_explicit_route_required_in_default_format(self):
        self.write(DOCUMENT.replace('- Route: /login', ''))
        self.validate(error='route')
        self.validate('--structure-only')

    def test_unknown_route_rejected(self):
        for value in ('TBD', 'chưa biết', '?'):
            with self.subTest(value=value):
                self.write(DOCUMENT.replace('/login', value))
                self.validate(error='route')
        self.write(DOCUMENT.replace('/login', 'chưa có, chờ PM chốt tên trang'))
        self.validate()

    def test_filler_section_rejected(self):
        self.write(DOCUMENT.replace('Submit credentials', 'TBD'))
        self.validate(error='section D has no content')
        self.write(DOCUMENT.replace('Submit credentials', '| Bước | Mô tả |\n|---|---|\n| TBD | chưa rõ |'))
        self.validate(error='section D has no content')

    def test_partial_filler_warns(self):
        self.write(DOCUMENT.replace('Submit credentials', 'Submit credentials\n\n- Timeout: TBD'))
        self.assertIn('section D: 1 filler', str(self.validate()['warnings']))

    def test_unfilled_template_rejected(self):
        self.write((SKILL / 'assets/screen-design-template.md').read_text(encoding='utf8'))
        self.validate(error='placeholder')
