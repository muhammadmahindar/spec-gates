import csv
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
STUB = '''#!/usr/bin/env python3
import sys
from pathlib import Path
if sys.argv[-3:]==['auth','status','--json']:
    print('{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty","subscriptionType":"pro"}')
    sys.exit(0)
prompt = sys.stdin.buffer.read().decode('utf-8')
location = Path(__file__).parent
if '**scope**' in prompt and (location / 'flaky').exists():
    (location / 'flaky').unlink()
    print('cut short')
    sys.exit()
if '**scope**' in prompt and (location / 'broken').exists():
    sys.exit(1)
if '**scope**' in prompt and (location / 'drift').exists():
    (location / 'repo/later.txt').write_text('changed while running')
if prompt.startswith('Reply with two lines:'):
    print('ready')
elif 'independent checker' in prompt:
    print('MATCHES')
elif 'spec-comprehension' in prompt:
    print('What this proposes: service')
elif 'plan-comprehension' in prompt:
    print('What this plan builds: service')
else:
    print('NO FINDINGS')
print('END OF REVIEW')
'''


class Combined(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='combined trial ')
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        cmd = root / 'stub'
        cmd.write_text(STUB)
        cmd.chmod(0o700)
        self.repo = root / 'repo'
        self.folder = Path('work/specs/001-feature')
        self.reviews = self.repo / self.folder / 'reviews'
        self.reviews.mkdir(parents=True)
        self.env = dict(os.environ, GOLDFISH_CMD=str(cmd), GOLDFISH_SETTINGS='', SPEC_DIR='work/specs')
        self.call('git', 'init', '-q')
        (self.repo / 'work/specs/RULES.md').write_text('## Commands\nBuild: none\n')
        (self.reviews.parent / 'status.md').write_text('before')
        self.base = self.call(SCRIPTS / 'snap.sh', 'take')
        ready = self.reviews / '0-ready-brief.md'
        self.call(sys.executable, SCRIPTS / 'brief.py', '--ready', ready)
        self.call(SCRIPTS / 'goldfish.sh', '--no-setup', ready, self.reviews / '0-ready-report.md', self.base)
        for name in ['spec.md', 'plan.md', 'tasks.md', 'test-plan.md']:
            (self.reviews.parent / name).write_text('first ' + name)

    def call(self, *args, ok=True):
        result = subprocess.run(args, cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode == 0, ok, (args, result.stdout, result.stderr))
        return (result.stdout if ok else result.stderr).strip()

    def review(self, n, *args, mode='auto', ok=True):
        return self.call(sys.executable, SCRIPTS / 'combined.py', self.folder, '--base', self.base,
                         '--round', str(n), '--decide', mode, '--jobs', '2', *args, ok=ok)

    def rows(self):
        with (self.reviews / 'goldfish-runs.tsv').open() as file:
            return list(csv.DictReader(file, delimiter='\t'))[1:]

    def test_initial_and_confirmation_are_complete_and_blind(self):
        self.review(1)
        rows = self.rows()
        self.assertEqual(len(rows), 5)
        self.assertEqual({r['base'] for r in rows}, {self.base})
        self.assertEqual(len({r['snapshot'] for r in rows}), 1)
        self.assertEqual({r['setup'] for r in rows}, {'skipped'})
        self.assertEqual({r['result'] for r in rows}, {'ok'})
        spec = (self.reviews / '1-combined-r1-spec-comprehension-brief.md').read_text(encoding='utf-8')
        self.assertNotIn('plan.md', spec)
        self.assertNotIn('## Commands', spec)
        other = (self.reviews / '1-combined-r1-scope-brief.md').read_text(encoding='utf-8')
        for lens in ['scope', 'clarity', 'assumptions', 'code-fit', 'rules', 'risk', 'design', 'coverage', 'order', 'test-plan', 'consistency']:
            self.assertIn('**' + lens + '**:', other)
        self.assertIn('SIZE=S', other)
        self.assertEqual((self.reviews / '1-combined-r1-paraphrase-spec.md').read_text(encoding='utf-8'), 'first spec.md')
        self.assertNotIn('PASS', (self.reviews / '1-combined-r1-gate.md').read_text(encoding='utf-8'))
        self.review(2)
        self.assertEqual(len(self.rows()), 10)
        for brief in self.reviews.glob('1-combined-r2-*-brief.md'):
            self.assertNotIn('1-combined-r1', brief.read_text(encoding='utf-8'))
        self.review(2, ok=False)
        self.assertEqual(len(self.rows()), 10)
        self.assertEqual((self.reviews.parent / 'status.md').read_text(encoding='utf-8'), 'before')

    def test_only_recheck_gets_its_findings_and_correct_prior_reports(self):
        self.review(1)
        (self.reviews.parent / 'spec.md').write_text('corrected')
        self.review(2, ok=False)
        self.review(2, '--fix', 'spec', ok=False)
        self.assertEqual(len(self.rows()), 5)
        (self.reviews / '1-combined-r2-fix-recheck-1-findings.md').write_text('ONE ACTED ON')
        self.review(2, '--fix', 'spec')
        self.assertEqual(len(self.rows()), 12)
        fix = (self.reviews / '1-combined-r2-fix-recheck-1-brief.md').read_text(encoding='utf-8')
        self.assertIn('ONE ACTED ON', fix)
        self.assertIn('1-combined-r1-spec-comprehension-report.md', fix)
        self.assertIn('1-combined-r1-paraphrase-1-report.md', fix)
        self.assertNotIn('1-combined-r1-plan', fix)
        self.assertIn('the fix alone', fix)
        for file in self.reviews.glob('1-combined-r2-*-brief.md'):
            if 'fix-recheck' not in file.name:
                self.assertNotIn('ONE ACTED ON', file.read_text(encoding='utf-8'))
        (self.reviews.parent / 'spec.md').write_text('corrected again')
        (self.reviews / '1-combined-r3-fix-recheck-1-findings.md').write_text('ONE STILL OPEN')
        self.review(3, '--fix', 'spec')
        fix = (self.reviews / '1-combined-r3-fix-recheck-1-brief.md').read_text(encoding='utf-8')
        self.assertIn('1-combined-r2-fix-recheck-1-report.md', fix)
        self.assertIn('1-combined-r2-paraphrase-3-report.md', fix)
        self.assertNotIn('1-combined-r1-', fix)

    def test_all_lens_groups_are_rechecked_separately(self):
        self.review(1)
        for i, name in enumerate(('spec.md', 'plan.md', 'tasks.md'), 1):
            (self.reviews.parent / name).write_text(f'updated {name}')
            (self.reviews / f'1-combined-r2-fix-recheck-{i}-findings.md').write_text(f'private-group-{i}')
        self.review(2, '--jobs', '1', '--fix', 'spec', '--fix', 'other', '--fix', 'plan')
        current = self.rows()[5:]
        self.assertEqual(len(current), 10)
        self.assertEqual([Path(row['report']).name for row in current[:2]], [
            '1-combined-r2-scope-report.md', '1-combined-r2-spec-comprehension-report.md',
        ])
        self.assertEqual(len({r['snapshot'] for r in current}), 1)
        for i, title in enumerate(('spec-comprehension', 'plan-comprehension', 'scope'), 1):
            text = (self.reviews / f'1-combined-r2-fix-recheck-{i}-brief.md').read_text(encoding='utf-8')
            self.assertIn(f'1-combined-r1-{title}-report.md', text)
            self.assertIn(f'private-group-{i}', text)
            self.assertEqual(text.count('private-group-'), 1)
            if i == 3:
                self.assertNotIn('paraphrase-', text)
            else:
                self.assertIn(f'r1-paraphrase-{i}-report.md', text)
        for file in self.reviews.glob('1-combined-r2-*-brief.md'):
            if 'fix-recheck' not in file.name:
                self.assertNotIn('private-group-', file.read_text(encoding='utf-8'))

    def test_retry_retains_both_attempts_and_history_is_not_rewritten(self):
        (self.repo.parent / 'flaky').touch()
        self.review(1)
        self.assertEqual(len(self.rows()), 6)
        text = (self.reviews / '1-combined-r1-gate.md').read_text(encoding='utf-8')
        for suffix in ('', '-a2'):
            self.assertIn('1-combined-r1-scope' + suffix + '-report.md', text)
        (self.reviews / '1-combined-r1-scope-a2-report.md').write_text('changed')
        self.review(2, ok=False)
        self.assertEqual(len(self.rows()), 6)

    def test_stops_after_two_failures_instead_of_starting_queued_reviews(self):
        (self.repo.parent / 'broken').touch()
        self.review(1, '--jobs', '1', ok=False)
        self.assertEqual([r['result'] for r in self.rows()], ['exit-1', 'exit-1'])
        self.assertFalse((self.reviews / '1-combined-r1-gate.md').exists())

    def test_mid_review_change_cannot_be_recorded_as_the_reviewed_state(self):
        (self.repo.parent / 'drift').touch()
        self.assertIn('changed during review', self.review(1, ok=False))
        self.assertEqual(len(self.rows()), 5)
        self.assertFalse((self.reviews / '1-combined-r1-gate.md').exists())

    def test_spec_must_not_outsource_its_check_to_the_test_plan(self):
        path = self.reviews.parent / 'spec.md'
        path.write_text('Request: Check: R9-C1.\n- R1 (core): behavior. Check: R1-C1, R1-C2.\n')
        error = self.review(1, ok=False)
        self.assertIn('spec.md:2', error)
        self.assertEqual(self.rows(), [])
        path.write_text('Request: Check: R9-C1.\n- R1 (core): behavior. Check: S1.1.\n- R2 (core): behavior. Check: input A produces B (R2-C1).\n')
        self.review(1, mode='user')
        self.assertEqual(len(self.rows()), 3)

    def test_missing_artifact_never_spends_a_review(self):
        (self.reviews.parent / 'test-plan.md').unlink()
        self.review(1, ok=False)
        self.assertEqual(self.rows(), [])
        self.assertFalse(list(self.reviews.glob('1-combined-*')))

    def test_no_code_in_planning_and_no_machine_approval_in_mixed(self):
        code = self.repo / 'production.txt'
        code.write_text('not reviewed')
        self.review(1, ok=False)
        self.assertEqual(self.rows(), [])
        code.unlink()
        self.review(1, mode='mixed')
        self.assertEqual(len(self.rows()), 3)
        self.assertFalse(list(self.reviews.glob('*paraphrase*')))
        self.review(2, mode='user', ok=False)
        self.review(2, mode='auto', ok=False)
        self.review(3, mode='mixed', ok=False)
        self.assertEqual(len(self.rows()), 3)
