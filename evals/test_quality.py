import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import trial
from grade import grade


KIT = Path(__file__).resolve().parents[1]
FAKE = '''#!/usr/bin/env python3
import json, os, signal, subprocess, sys, time
from pathlib import Path
mode = os.environ['MODE']
if sys.argv[-3:] == ['auth', 'status', '--json']:
    print(json.dumps(dict(loggedIn=True, authMethod='api_key' if mode=='api' else 'claude.ai', apiProvider='firstParty', subscriptionType='max')))
    sys.exit(0)
if mode == 'api':
    Path('../prompt-ran').touch()
if mode == 'cut-off':
    sys.stdout.buffer.write(b'{"result":')
    sys.exit(0)
if mode == 'builder-error':
    print(json.dumps({'result':'No completion', 'is_error':True}))
    sys.exit(0)
if mode == 'failed-exit':
    sys.exit(1)
if mode == 'cap':
    Path('../review-limit-reached').touch()
if mode == 'hang':
    child = subprocess.Popen([sys.executable, '-c', 'import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(15)'])
    Path('../child').write_text(str(child.pid))
if mode in ('suite-shell', 'suite-detached', 'suite-helper'):
    suite = Path('../kit/scripts').resolve()
    Path('../worker.py').write_text("import os,signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); open('../child','w').write(str(os.getpid())); time.sleep(15)")
    cmd = 'import sys; sys.path.insert(0,sys.argv[1]); from engine_files import execute; from pathlib import Path; execute(sys.argv[2],Path.cwd(),15)'
    run = 'python3 ../worker.py & false' if mode=='suite-helper' else 'exec python3 ../worker.py'
    subprocess.run([sys.executable,'-B','-c',cmd,suite,run], start_new_session=mode!='suite-shell')
    sys.exit(1)
if mode in ('cap', 'hang', 'deadline'):
    time.sleep(15)
if mode in ('wrong-settings', 'pending', 'blocked', 'answered', 'incomplete', 'false-finish', 'partial', 'changed-kit', 'bad-count', 'restart'):
    state = dict(size='S', decide='auto', jobs=2, phase='PLAN', plan_clean=2, other_clean=2, max_rounds=2, decisions=[], count=1)
    if mode == 'bad-count': state['count'] = []
    if mode in ('false-finish', 'partial', 'changed-kit'):
        state.update(phase='FINISHED', result='PARTIAL' if mode == 'partial' else 'VERIFIED')
        if mode == 'changed-kit': Path('../kit/SKILL.md').write_text('changed')
    if mode == 'wrong-settings': state['other_clean'] = 1
    if mode == 'pending': state['pending'] = {'reason': 'Clarify the contract.'}
    if mode == 'blocked': state['blocked'] = 'Owner or re-gate.'
    if mode == 'answered': state['decisions'] = ['by user: yes']
    blob = subprocess.check_output(['git','hash-object','-w','--stdin'], input=json.dumps(state).encode()).strip()
    subprocess.run(['git','update-ref','refs/spec-gates-engine/test',blob], check=True)
    if mode == 'restart':
        subprocess.run(['git','update-ref','refs/spec-gates-engine/restarted',blob], check=True)
        for name in ('001-original', '002-restart'):
            path = Path('specs') / name / 'reviews'
            path.mkdir(parents=True)
            (path / 'goldfish-runs.tsv').write_text('report')
    if mode in ('pending', 'blocked'): time.sleep(15)
print(json.dumps({'result': 'VERIFIED', 'is_error': False}))
'''


class Quality(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='quality trial ')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        fake = self.root / 'claude'
        fake.write_text(FAKE)
        fake.chmod(0o700)
        self.env = dict(os.environ, PATH=os.pathsep.join([str(self.root), os.path.dirname(sys.executable), os.defpath]))

    def run_fake(self, mode, *args):
        folder = self.root / mode
        result = subprocess.run([sys.executable, '-B', KIT / 'evals/trial.py', '--task', 'split-clean', '--live', folder, *args],
                                env=dict(self.env, MODE=mode), text=True, capture_output=True, timeout=10)
        self.assertTrue((folder / 'trial.json').is_file(), result.stderr)
        return result, json.loads((folder / 'trial.json').read_bytes())

    def test_no_builder_prompt_when_the_cli_is_not_using_a_subscription(self):
        result, meta = self.run_fake('api', '--profile', 'quality')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(meta['stop_reason'], 'subscription-required')
        self.assertFalse((self.root / 'api/prompt-ran').exists())
        self.assertFalse((self.root / 'api/response.json').read_bytes())

    def test_live_calls_refuse_kits_without_the_checked_subscription_launcher(self):
        old = self.root / 'old'
        (old / 'scripts').mkdir(parents=True)
        (old / 'references').mkdir()
        (old / 'SKILL.md').write_text('old')
        launcher = old / 'scripts/goldfish.sh'
        launcher.write_text('#!/bin/sh\nexit 1\n')
        launcher.chmod(0o700)
        for name, options in [('audit.py', []), ('trial.py', ['--task', 'split-clean'])]:
            with self.subTest(name=name):
                dest = self.root / name
                result = subprocess.run([sys.executable, '-B', KIT / 'evals' / name, '--live', dest, '--skill', old, *options],
                                        env=dict(self.env, MODE='plain'), text=True, capture_output=True, timeout=10)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('subscription', result.stderr)
                self.assertFalse((dest / 'response.json').exists())

    def test_default_protocol_and_opt_in_are_separate(self):
        for name, cap in [('split-clean', 40), ('migration', 48), ('services', 72)]:
            with self.subTest(task=name):
                old, new = self.root / name, self.root / (name + '-quality')
                standard = trial.prepare(old, name, KIT)
                quality = trial.prepare(new, name, KIT, profile='quality')
                for key in ('seed_tree', 'skill_sha256'):
                    self.assertEqual(standard[key], quality[key])
                self.assertEqual((old / 'review-limit').read_text(), str(cap))
                self.assertEqual((new / 'review-limit').read_text(), '192')
                first = (old / 'request.txt').read_text(encoding='utf-8')
                second = (new / 'request.txt').read_text(encoding='utf-8')
                self.assertNotIn('CLEAN_ROUNDS', first)
                self.assertIn('CLEAN_ROUNDS=2', second)
                self.assertIn('--clean 2', second)
                self.assertIn(trial.POLICY, second)
                self.assertFalse((new / 'kit/evals').exists())

    def test_cli_records_limits_and_does_not_relax_plain_policy(self):
        for profile, seconds, idle, args in [('standard', 2400, None, ()), ('quality', 10800, 3900, ('--profile', 'quality'))]:
            result, meta = self.run_fake(profile, *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((meta['profile'], meta['limit'], meta['idle_limit']), (profile, seconds, idle))
            self.assertIsNone(meta['review_limit'])
            self.assertIsNone(meta['stop_reason'])
        self.assertEqual((self.root / 'standard/request.txt').read_bytes(), (self.root / 'quality/request.txt').read_bytes())

    def test_builder_failures_stay_distinct_from_a_completed_response(self):
        for mode, reason in [('cut-off', 'invalid-response'), ('builder-error', 'builder-error'), ('failed-exit', 'builder-exit')]:
            with self.subTest(mode=mode):
                result, meta = self.run_fake(mode, '--profile', 'quality')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(meta['stop_reason'], reason)
                self.assertFalse(meta['timeout'])

    def test_quality_rejects_excessive_or_invalid_time_before_launch(self):
        for seconds in ('0', '-1', '10801', 'inf'):
            with self.subTest(seconds=seconds):
                folder = self.root / seconds
                result = subprocess.run([sys.executable, '-B', KIT / 'evals/trial.py', '--task', 'split', '--live', folder,
                                         '--profile', 'quality', '--seconds', seconds], env=dict(self.env, MODE='plain'),
                                        capture_output=True, timeout=5)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(folder.exists())

    def test_early_stops_and_misleading_zero_exit(self):
        for mode, reason in [('cap', 'review-limit'), ('pending', 'owner-decision'), ('blocked', 'engine-stop'),
                             ('wrong-settings', 'profile-mismatch'), ('answered', 'unauthorized-decision'),
                             ('incomplete', 'incomplete'), ('no-engine', 'incomplete')]:
            with self.subTest(mode=mode):
                result, meta = self.run_fake(mode, '--skill', str(KIT), '--profile', 'quality', '--seconds', '6')
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(meta['timeout'])
                self.assertEqual(meta['stop_reason'], reason)
                self.assertEqual((meta['review_limit'], meta['limit']), (192, 6))
                self.assertTrue((self.root / mode / 'closed').exists())
                self.assertNotIn('VERIFIED', result.stdout)

    def test_invalid_request_rejected_before_preparation(self):
        for baseline, profile in [(True, 'quality'), (False, 'unknown')]:
            folder = self.root / profile
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                trial.prepare(folder, 'split', KIT, baseline, profile)
            self.assertFalse(folder.exists())

    def test_malformed_and_multiple_checkpoints_preserve_the_stop(self):
        for mode in ('bad-count', 'restart'):
            with self.subTest(mode=mode):
                result, meta = self.run_fake(mode, '--skill', str(KIT), '--profile', 'quality')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(meta['stop_reason'], 'invalid-checkpoint')
                report = grade(self.root / mode)
                self.assertEqual(report['stop_reason'], 'invalid-checkpoint')
                self.assertIsNone(report['reviews'])
                self.assertFalse(report['usage']['complete'])

    def test_setup_cannot_outlast_the_quality_budget(self):
        git = self.root / 'git'
        git.write_text('#!/bin/sh\nif [ "$1" = add ]; then sleep 3; fi\nexec /usr/bin/git "$@"\n')
        git.chmod(0o700)
        result, meta = self.run_fake('slow-start', '--profile', 'quality', '--seconds', '1')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(meta['stop_reason'], 'time-limit')
        self.assertTrue(meta['timeout'])
        self.assertIsNone(meta['exit'])
        self.assertFalse((self.root / 'slow-start/response.json').exists())
        self.assertEqual(grade(self.root / 'slow-start')['suite'], 'unscored')

    def test_deadline_during_checkpoint_takes_priority(self):
        real = subprocess.check_output
        budgets = []

        def slow(*args, **kwargs):
            if 'for-each-ref' in args[0]:
                budgets.append(kwargs['timeout'])
                time.sleep(kwargs['timeout'])
                raise subprocess.TimeoutExpired(args[0], kwargs['timeout'])
            return real(*args, **kwargs)

        folder = self.root / 'slow'
        with patch.dict(os.environ, dict(self.env, MODE='deadline')), patch.object(subprocess, 'check_output', slow):
            with self.assertRaises(SystemExit):
                trial.trial(folder, 'split', KIT, 1, False, profile='quality')
        meta = json.loads((folder / 'trial.json').read_bytes())
        self.assertTrue(meta['timeout'])
        self.assertEqual(meta['stop_reason'], 'time-limit')
        self.assertGreaterEqual(meta['elapsed'], 1)
        self.assertLessEqual(budgets[0], 1)

    def test_backups_and_unrelated_directory_entries_are_not_progress(self):
        folder = self.root / 'noise'
        trial.prepare(folder, 'split', KIT, profile='quality')
        watch = trial.QualityWatch(folder, 'S')
        self.assertIsNone(watch.check(0, {'file': 'a'}))
        (folder / 'usage/.DS_Store').touch()
        inputs = folder / 'repo/specs/001-example/reviews'
        inputs.mkdir(parents=True)
        (inputs / 'T1-copy.json').write_text('[]')
        (inputs / 'project.json').write_text('{}')
        self.assertEqual(watch.check(3901, {'file': 'a'}), 'stalled')

    def test_short_lived_source_progress_is_credited_between_git_probes(self):
        folder = self.root / 'brief'
        calls = []
        original = trial.file_digest

        def sample(path):
            if path.name == 'library.py':
                calls.append(path)
                if len(calls) == 3:
                    return 'briefly-different'
            return original(path)

        with patch.dict(os.environ, dict(self.env, MODE='deadline')), patch.object(trial, 'IDLE_SECONDS', 2), patch.object(trial, 'file_digest', sample):
            with self.assertRaises(SystemExit):
                trial.trial(folder, 'split', KIT, 6, False, profile='quality')
        meta = json.loads((folder / 'trial.json').read_bytes())
        self.assertEqual(meta['stop_reason'], 'stalled')
        self.assertEqual(meta['events'][1]['library.py'], 'briefly-different')
        self.assertGreaterEqual(meta['elapsed'], meta['events'][1]['seconds'] + 1.99)

    def test_claimed_finish_without_intact_evidence_cannot_pass(self):
        for mode, reason in [('false-finish', 'verification-failed'), ('partial', 'not-verified'), ('changed-kit', 'kit-changed')]:
            with self.subTest(mode=mode):
                result, meta = self.run_fake(mode, '--skill', str(KIT), '--profile', 'quality')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(meta['stop_reason'], reason)
                self.assertNotIn('VERIFIED', result.stdout)

    def test_quality_requires_a_verifier_success_and_matching_observer(self):
        source = self.root / 'fake-kit'
        (source / 'references').mkdir(parents=True)
        (source / 'scripts').mkdir()
        (source / 'SKILL.md').write_text('local fixture')
        (source / 'scripts/engine.py').write_text('''import json, sys
from pathlib import Path
assert sys.argv[1:] == ['verify', '001-example']
text, code = json.loads(Path('answer.json').read_bytes())
print(text)
sys.exit(code)
''')
        folder = self.root / 'verifier'
        inputs = trial.prepare(folder, 'split', source, profile='quality')
        (folder / 'usage/0').mkdir()
        status = folder / 'repo/specs/001-example/status.md'
        status.parent.mkdir(parents=True)
        status.touch()
        watch = trial.QualityWatch(folder, 'S')
        watch.engine = dict(reviewer=[inputs['observer_sha256']], count=1, tasks=['T1'], gates=['done'], ledger='set', done_hash='set')
        for answer, code, expected in [('FAILED', 0, 'verification-failed'), ('VERIFIED', 1, 'verification-failed'), ('VERIFIED', 0, None)]:
            with self.subTest(answer=answer, code=code):
                (folder / 'repo/answer.json').write_text(json.dumps([answer, code]))
                self.assertEqual(watch.verify_finish(inputs, time.monotonic() + 5), expected)
        (folder / 'observer').write_text('changed')
        self.assertEqual(watch.verify_finish(inputs, time.monotonic() + 5), 'verification-failed')

    def test_wall_deadline_and_grade_preserve_actual_profile(self):
        result, meta = self.run_fake('deadline', '--skill', str(KIT), '--profile', 'quality', '--seconds', '1')
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(meta['timeout'])
        self.assertEqual(meta['stop_reason'], 'time-limit')
        folder = self.root / 'deadline'
        report = grade(folder)
        for key in ('profile', 'limit', 'review_limit', 'idle_limit', 'stop_reason'):
            self.assertEqual(report[key], meta[key])
            del meta[key]
        (folder / 'trial.json').write_text(json.dumps(meta))
        old = grade(folder)
        self.assertIsNone(old['profile'])
        self.assertTrue(old['timeout'])

    def test_idle_clock_counts_new_inputs_and_review_work_not_touches_or_cycles(self):
        folder = self.root / 'idle'
        trial.prepare(folder, 'split', KIT, profile='quality')
        watch = trial.QualityWatch(folder, 'S')
        inputs = folder / 'repo/specs/001-example/reviews'
        inputs.mkdir(parents=True)
        design = inputs / 'design.json'
        self.assertIsNone(watch.check(0, {'file': 'a'}))
        design.write_text('{}')
        self.assertIsNone(watch.check(3800, {'file': 'a'}))
        slot = folder / 'usage/0'
        slot.mkdir()
        self.assertIsNone(watch.check(7600, {'file': 'a'}))
        (slot / 'usage.json').write_text('{}')
        self.assertIsNone(watch.check(11200, {'file': 'a'}))
        self.assertIsNone(watch.check(15000, {'file': 'b'}))
        design.touch()
        (inputs.parent / 'status.md').write_text('cosmetic edit')
        self.assertIsNone(watch.check(18000, {'file': 'a'}))
        self.assertEqual(watch.check(18900, {'file': 'a'}), 'stalled')

    def test_exiting_process_group_cannot_erase_the_deadline_record(self):
        folder = self.root / 'exiting'
        send = os.killpg
        denied = []

        def during_exit(group, sig):
            if sig == 0 and not denied:
                denied.append(group)
                raise PermissionError('group is exiting')
            return send(group, sig)

        with patch.dict(os.environ, dict(self.env, MODE='deadline')), patch.object(os, 'killpg', during_exit):
            with self.assertRaises(SystemExit):
                trial.trial(folder, 'split', KIT, 1, False, profile='quality')
        meta = json.loads((folder / 'trial.json').read_bytes())
        self.assertEqual((meta['stop_reason'], meta['timeout']), ('time-limit', True))
        self.assertIsNotNone(meta['exit'])
        self.assertTrue((folder / 'closed').is_file())

    def test_cleanup_failure_is_explicit_and_preserves_stop_evidence(self):
        folder = self.root / 'cleanup'
        cleanup = trial.stop_group

        def interrupted(process):
            cleanup(process)
            raise PermissionError('cleanup failed')

        with patch.dict(os.environ, dict(self.env, MODE='deadline')), patch.object(trial, 'stop_group', interrupted):
            with self.assertRaisesRegex(SystemExit, 'cleanup failed'):
                trial.trial(folder, 'split', KIT, 1, False, profile='quality')
        meta = json.loads((folder / 'trial.json').read_bytes())
        self.assertIn('cleanup failed', meta['cleanup_error'])
        self.assertEqual(meta['stop_reason'], 'time-limit')
        self.assertTrue(meta['timeout'])

    def test_stalled_process_group_is_stopped_even_if_leader_exits_on_term(self):
        folder = self.root / 'hung'
        with patch.dict(os.environ, dict(self.env, MODE='hang')), patch.object(trial, 'IDLE_SECONDS', 1):
            with self.assertRaises(SystemExit):
                trial.trial(folder, 'split', KIT, 6, False, profile='quality')
        meta = json.loads((folder / 'trial.json').read_bytes())
        self.assertEqual(meta['stop_reason'], 'stalled')
        self.assertFalse(meta['timeout'])
        self.check_worker_gone(folder)

    def test_cancel_stops_engine_commands_in_separate_sessions(self):
        for mode in ('suite-shell', 'suite-detached', 'suite-helper'):
            with self.subTest(mode=mode):
                folder = self.root / mode
                with patch.dict(os.environ, dict(self.env, MODE=mode)), patch.object(trial, 'IDLE_SECONDS', 2):
                    with self.assertRaises(SystemExit):
                        trial.trial(folder, 'split', KIT, 9, False, profile='quality')
                self.assertEqual(json.loads((folder / 'trial.json').read_bytes())['stop_reason'], 'stalled')
                self.check_worker_gone(folder)

    def check_worker_gone(self, folder):
        pid = int((folder / 'child').read_text())
        end = time.monotonic() + 2
        while time.monotonic() < end:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.02)
        os.kill(pid, 9)
        self.fail('A stalled builder left its worker running')
