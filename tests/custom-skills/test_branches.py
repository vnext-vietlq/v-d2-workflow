"""Exercise the skill's Git probes and examples in an isolated repository.

For agent decisions use the companion branch-pressure.md scenarios.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[2] / 'skills/using-git-branches'


class BranchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        self.env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
        self.git('init', '-b', 'develop', '--template=')
        self.git('config', 'user.name', 'Local User')
        self.git('config', 'user.email', 'local@example.invalid')
        (self.root / 'login').write_text('fix\n', encoding='utf-8')
        self.git('add', 'login')

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, env=self.env,
                                       text=True, encoding='utf-8').strip()

    def check_identity(self):
        # Only run the four allowlisted probes that appear in the skill.
        guide = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
        name = self.git('config', 'user.name')
        email = self.git('config', 'user.email')
        for role in ('AUTHOR', 'COMMITTER'):
            var = f'GIT_{role}_IDENT'
            self.assertIn(f'`git var {var}`', guide)
            ident = self.git('var', var).rsplit(' ', 2)[0]
            if ident != f'{name} <{email}>':
                return role
        return None

    def test_identity_overrides_are_visible_before_commit(self):
        for role in ('AUTHOR', 'COMMITTER'):
            with self.subTest(role=role):
                key = f'GIT_{role}_EMAIL'
                self.env[key] = 'unexpected@example.invalid'
                self.assertEqual(role, self.check_identity())
                del self.env[key]
        self.assertEqual(self.git('status', '--porcelain'), 'A  login')
        self.assertEqual(self.git('branch', '--show-current'), 'develop')

    def test_ticket_commit_on_existing_branch(self):
        guide = (SKILL / 'references/branch-and-commit.md').read_text(encoding='utf-8')
        row = next(line for line in guide.splitlines() if line.startswith('| VGate fix'))
        branch, subject = (field.strip() for field in row.split('|')[2:4])
        self.assertEqual(self.git('check-ref-format', '--branch', branch), 'fix/vgate-id-1234-login')
        self.assertIsNone(self.check_identity())
        self.git('commit', '-m', subject)
        self.assertEqual(self.git('branch', '--show-current'), 'develop')
        self.assertEqual(self.git('branch', '--format=%(refname:short)'), 'develop')
        self.assertEqual(self.git('log', '-1', '--format=%s'), 'fix: [vgate-id-1234] correct login')
        self.assertEqual(self.git('log', '-1', '--format=%ae %ce'),
                         'local@example.invalid local@example.invalid')
