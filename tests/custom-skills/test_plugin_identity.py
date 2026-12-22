"""Cross-platform checks for the fork's plugin and marketplace identities."""
import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = 'v-d2-workflow'


class PluginIdentity(unittest.TestCase):
    def test_marketplaces(self):
        for directory in ('.agents/plugins', '.claude-plugin', '.muse-plugin'):
            with self.subTest(directory=directory):
                data = json.loads((ROOT / directory / 'marketplace.json').read_text('utf8'))
                self.assertEqual(data['name'], 'vnext')
                self.assertEqual([p['name'] for p in data['plugins']], [PLUGIN])

    def test_manifests(self):
        paths = [*ROOT.glob('.*-plugin/plugin.json'), ROOT / 'package.json', ROOT / 'gemini-extension.json']
        for path in paths:
            with self.subTest(path=path):
                data = json.loads(path.read_text('utf8'))
                self.assertEqual(data['name'], PLUGIN)
                for item in (data, data.get('interface', {})):
                    if 'displayName' in item:
                        self.assertEqual(item['displayName'], 'V-D2 Workflow')
        self.assertIn('name: ' + PLUGIN, (ROOT / '.hermes-plugin/plugin.yaml').read_text('utf8').splitlines())

    def test_muse_skill_inventory(self):
        data = json.loads((ROOT / '.muse-plugin/plugin.json').read_text('utf8'))
        declared = data['capabilities']['skills']
        self.assertCountEqual([(item['id'], item['path']) for item in declared],
                              [(p.parent.name, p.relative_to(ROOT).as_posix())
                               for p in ROOT.glob('skills/*/SKILL.md')])

    def test_skill_references(self):
        paths = [*ROOT.glob('skills/**/*.md'), ROOT / 'hooks/session-start',
                 ROOT / '.hermes-plugin/__init__.py', ROOT / '.pi/extensions/superpowers.ts',
                 ROOT / '.opencode/plugins/superpowers.js']
        stale = [p.relative_to(ROOT).as_posix() for p in paths
                 if re.search(r'(?<![\w-])superpowers:', p.read_text('utf8'))]
        self.assertEqual(stale, [])
        self.assertIn(PLUGIN + ':using-superpowers', (ROOT / 'hooks/session-start').read_text('utf8'))
