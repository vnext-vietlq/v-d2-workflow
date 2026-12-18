"""Offline coverage for the GitLab workflow's public CLI."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[2] / 'skills/gitlab-workflow/scripts'


class GitLabWorkflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
                        FORGE_GITLAB_HOSTS='')
        self.git('init', '-q')

    def git(self, *args):
        subprocess.run(['git', *args], cwd=self.root, env=self.env, check=True)

    def forge(self, *args, ok=True):
        run = subprocess.run([sys.executable, '-B', SCRIPTS / 'forge.py', *args],
                             cwd=self.root, env=self.env, capture_output=True)
        result = json.loads(run.stdout)
        self.assertEqual(run.returncode == 0, ok, result['errors'])
        return result

    def review(self, scope, mode='staged'):
        result = self.forge('collect-review-context', '--mode', mode, '--scope', scope)
        return result['data']

    def test_relative_scopes_select_same_file(self):
        (self.root / 'file.txt').write_text('included\n')
        (self.root / 'other.txt').write_text('excluded\n')
        self.git('add', '-A')
        for scope in ('file.txt', './file.txt', r'.\file.txt', '././file.txt'):
            with self.subTest(scope=scope):
                data = self.review(scope)
                self.assertEqual([f['new_path'] for f in data['files']], ['file.txt'])
                self.assertEqual(data['coverage']['status'], 'complete')

    def test_untracked_directory_scope(self):
        (self.root / 'app').mkdir()
        (self.root / 'app/new.ts').write_text('new\n')
        data = self.review('./app/', 'working-tree')
        self.assertEqual([f['new_path'] for f in data['files']], ['app/new.ts'])

    def test_brackets_do_not_match_sibling(self):
        for directory in ('[id]', 'i'):
            (self.root / directory).mkdir()
            (self.root / directory / 'page.tsx').write_text(directory + '\n')
        self.git('add', '-A')
        data = self.review('[id]')
        self.assertEqual([f['new_path'] for f in data['files']], ['[id]/page.tsx'])
        patch = data['files'][0]['patch']
        self.assertIn('+[id]', patch)
        self.assertNotIn('a/i/page.tsx', patch)
        self.assertEqual(data['coverage']['status'], 'complete')

    def test_parent_traversal_rejected(self):
        result = self.forge('collect-review-context', '--scope', './dir/../file', ok=False)
        self.assertEqual(result['errors'][0]['code'], 'INVALID_INPUT')

    def test_self_hosted_identity_without_network_opt_in(self):
        result = self.forge('inspect-repository', '--provider', 'gitlab',
                            '--repository', 'https://gitlab.example.test/g/p')
        self.assertEqual(result['repository']['api_base'], 'https://gitlab.example.test/api/v4')

    def test_mr_urls_and_host_allowlist(self):
        subprocess.run([sys.executable, '-B', SCRIPTS / 'selftest.py'],
                       cwd=self.root, env=self.env, check=True, capture_output=True)
