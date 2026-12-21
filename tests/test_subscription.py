import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


KIT = Path(__file__).resolve().parents[1]
SCRIPTS = KIT / 'scripts'
STATUS = dict(loggedIn=True, authMethod='claude.ai', apiProvider='firstParty', subscriptionType='max')
FAKE = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
root = Path(__file__).resolve().parent
args = sys.argv[1:]
checking = args[-3:] == ['auth', 'status', '--json']
payload = sys.stdin.read()
entry = dict(args=args, names=sorted(os.environ), prompt=payload, cwd=os.getcwd(),
             profile=os.environ.get('ANTHROPIC_CONFIG_DIR'), config=os.environ.get('CLAUDE_CONFIG_DIR'))
with (root/'calls').open('a') as out:
    out.write(json.dumps(entry)+'\\n')
if checking:
    print('private status diagnostic', file=sys.stderr)
    print((root/'status').read_text())
    sys.exit(1 if (root/'fail').exists() else 0)
print('ready')
print('END OF REVIEW')
'''


class Subscription(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='subscription fixture ')
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.repo = self.base / 'repo'
        self.records = self.repo / 'specs/001-demo/reviews'
        self.records.mkdir(parents=True)
        (self.repo / 'specs/001-demo/spec.md').write_text('target')
        self.cli = self.base / 'claude'
        self.cli.write_text(FAKE)
        self.cli.chmod(0o700)
        self.status = self.base / 'status'
        self.status.write_text(json.dumps(STATUS))
        self.config = self.base / 'subscription home'
        self.env = dict(HOME=str(self.base), CLAUDE_CONFIG_DIR=str(self.config), LANG='C', GOLDFISH_CMD=str(self.cli),
                        PATH=os.pathsep.join((str(self.base), str(Path(sys.executable).parent), os.defpath)))
        self.run_cmd('git', 'init', '-q')
        self.brief = self.records / 'ready.md'
        self.run_cmd(sys.executable, SCRIPTS / 'brief.py', '--ready', self.brief)
        self.snapshot = self.run_cmd(SCRIPTS / 'snap.sh', 'take').stdout.strip()

    def run_cmd(self, *args, check=True):
        return subprocess.run(args, cwd=self.repo, input='', env=self.env, capture_output=True, text=True, timeout=15, check=check)

    def launch(self, label='0-ready'):
        return self.run_cmd(SCRIPTS / 'goldfish.sh', '--no-setup', self.brief, self.records / (label+'.md'), self.snapshot, check=False)

    def calls(self):
        path = self.base / 'calls'
        return [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []

    def test_every_launch_requires_an_eligible_login_before_reading_a_prompt(self):
        for i, invalid in enumerate([dict(STATUS, loggedIn=False), dict(STATUS, authMethod='api_key'),
                                     dict(STATUS, authMethod='oauth_token'), dict(STATUS, authMethod='api_key_helper'),
                                     dict(STATUS, authMethod='third_party'), dict(STATUS, apiProvider='customEndpoint'),
                                     dict(STATUS, subscriptionType=None), dict(STATUS, subscriptionType='free'),
                                     dict(STATUS, apiKeySource='user'), dict(STATUS, loginExpiresAt='2020-01-01T00:00:00.000Z'),
                                     dict(STATUS, loginExpiresAt='not a date'), {}, None, 'malformed']):
            with self.subTest(invalid=invalid):
                self.status.write_text(invalid if isinstance(invalid, str) else json.dumps(invalid))
                result = self.launch('0-ready-denied-'+str(i))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('subscription', result.stderr)
        self.status.write_text(json.dumps(STATUS))
        (self.base / 'fail').touch()
        self.assertNotEqual(self.launch('0-ready-error').returncode, 0)
        self.assertTrue(self.calls())
        self.assertTrue(all(c['args'][-3:] == ['auth', 'status', '--json'] and not c['prompt'] for c in self.calls()))
        for f in self.records.iterdir():
            self.assertNotIn(b'private status diagnostic', f.read_bytes())
            self.assertNotIn(b'"loggedIn"', f.read_bytes())

    def test_subscription_checks_and_review_use_the_same_isolated_cli(self):
        overrides = ['ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL', 'ANTHROPIC_PROFILE',
                     'CLAUDE_CODE_OAUTH_TOKEN', 'CLAUDE_CODE_USE_BEDROCK', 'CLAUDE_CODE_USE_VERTEX',
                     'CLAUDE_CODE_USE_FOUNDRY', 'CLAUDE_CODE_USE_ANTHROPIC_AWS', 'CLAUDE_CODE_SIMPLE',
                     'CLAUDE_CODE_SESSION_ID', 'AWS_PROFILE', 'GOOGLE_APPLICATION_CREDENTIALS']
        self.env.update(dict.fromkeys(overrides, 'fixture'))
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.calls()), 2)
        status, review = self.calls()
        self.assertEqual(status['args'][-3:], ['auth', 'status', '--json'])
        self.assertEqual(status['prompt'], '')
        self.assertEqual(review['prompt'], self.brief.read_text())
        self.assertEqual(status['cwd'], review['cwd'])
        self.assertNotEqual(review['cwd'], str(self.repo))
        for call in (status, review):
            self.assertEqual(call['config'], str(self.config))
            self.assertFalse(set(call['names']).intersection(overrides))
            self.assertTrue(call['profile'])
            self.assertNotIn('--bare', call['args'])
            for opt in ('--safe-mode', '--restricted', '--strict-mcp-config', '--disable-slash-commands'):
                self.assertIn(opt, call['args'])
            self.assertEqual(call['args'][call['args'].index('--setting-sources')+1], '')
            settings = json.loads(call['args'][call['args'].index('--settings')+1])
            self.assertEqual(settings['forceLoginMethod'], 'claudeai')
            self.assertIs(settings['fastMode'], False)
        self.assertEqual(status['profile'], review['profile'])
        self.assertIn('--no-session-persistence', review['args'])
        self.assertEqual(review['args'][review['args'].index('--tools')+1], 'Read,Grep,Glob,Bash')
        self.status.write_text(json.dumps(dict(STATUS, authMethod='api_key')))
        self.assertNotEqual(self.launch('real-review').returncode, 0)
        self.assertEqual(len(self.calls()), 3)
        self.assertNotIn('private status diagnostic', (self.records / '0-ready.md.log').read_text())
        self.assertIn('REVIEW DID NOT RUN', (self.records / 'real-review.md').read_text())

    def test_settings_and_project_overrides_cannot_restore_api_billing(self):
        settings = self.base / 'settings.json'
        settings.write_text('{}')
        self.env['GOLDFISH_SETTINGS'] = str(settings)
        self.assertNotEqual(self.launch('0-ready-settings').returncode, 0)
        del self.env['GOLDFISH_SETTINGS']
        for key in ['ANTHROPIC_BASE_URL', 'CLAUDE_CODE_USE_VERTEX', 'CLAUDE_CONFIG_DIR', 'CLAUDE_CODE_OAUTH_TOKEN', 'AWS_PROFILE']:
            with self.subTest(key=key):
                (self.repo / 'specs/goldfish.conf').write_text('ENV='+key+'\n')
                self.snapshot = self.run_cmd(SCRIPTS / 'snap.sh', 'take').stdout.strip()
                self.assertNotEqual(self.launch('0-ready-'+key).returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_routing_probe_refuses_a_non_subscription_login(self):
        self.status.write_text(json.dumps(dict(STATUS, authMethod='api_key')))
        output = self.base / 'routes.json'
        result = self.run_cmd(sys.executable, '-B', KIT / 'evals/routing.py', '--live', output, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('subscription', result.stderr)
        self.assertTrue(self.calls())
        self.assertTrue(all(c['args'][-3:] == ['auth', 'status', '--json'] and not c['prompt'] for c in self.calls()))

    def test_no_implicit_cli_when_no_native_session_is_attached(self):
        del self.env['GOLDFISH_CMD']
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('session driver', result.stderr)
        self.assertEqual(self.calls(), [])

    def test_check_command_never_starts_a_review(self):
        for plan in ['pro', 'max', 'ultra', 'team', 'enterprise']:
            self.status.write_text(json.dumps(dict(STATUS, subscriptionType=plan)))
            result = self.run_cmd(sys.executable, '-I', SCRIPTS / 'subscription.py', 'check', check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('loggedIn', result.stdout)
        self.assertEqual(len(self.calls()), 5)
        self.assertFalse(any('-p' in c['args'] for c in self.calls()))
