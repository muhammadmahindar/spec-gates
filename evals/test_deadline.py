import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


class Deadline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'usage').mkdir()
        self.deadline = self.root / 'deadline'
        observer = self.root / 'observer'
        shutil.copyfile(Path(__file__).with_name('reviewer.py'), observer)
        shutil.copyfile(Path(__file__).resolve().parents[1] / 'scripts/subscription.py', self.root / 'subscription.py')
        fake = self.root / 'claude'
        fake.write_text('''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
if sys.argv[-3:] == ['auth','status','--json']:
    print(json.dumps(dict(loggedIn=True, authMethod='api_key' if Path('api').exists() else 'claude.ai', apiProvider='firstParty', subscriptionType='pro')))
    sys.exit(0)
Path('started').write_text(str(os.getpid()))
time.sleep(float(os.environ['RUNTIME']))
print(json.dumps({'result':'ready', 'is_error':False}))
''')
        fake.chmod(0o700)
        self.cmd = [sys.executable, str(observer), '--output-format', 'text']

    def invoke(self, remaining, runtime):
        self.deadline.write_text(str(time.time() + remaining))
        env = dict(os.environ, PATH=str(self.root) + os.pathsep + os.path.dirname(sys.executable), RUNTIME=str(runtime))
        return subprocess.run(self.cmd, cwd=self.root, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=8, start_new_session=True)

    def test_observed_review_checks_actual_cli_without_charging_a_slot_for_status(self):
        self.deadline.write_text(str(time.time() + 20))
        env = dict(HOME=str(self.root), PATH=str(self.root) + os.pathsep + os.path.dirname(sys.executable), RUNTIME='0')
        (self.root / 'observer').chmod(0o700)
        command = [sys.executable, '-I', self.root / 'subscription.py', 'review', '--cli', self.root / 'observer', '--scratch', self.root]
        (self.root / 'api').touch()
        denied = subprocess.run(command, cwd=self.root, env=env, capture_output=True, input='not sent', text=True, timeout=8)
        self.assertEqual(denied.returncode, 78)
        self.assertEqual(list((self.root / 'usage').iterdir()), [])
        self.assertFalse((self.root / 'started').exists())
        (self.root / 'api').unlink()
        allowed = subprocess.run(command, cwd=self.root, env=env, capture_output=True, input='ready', text=True, timeout=8)
        self.assertEqual((allowed.returncode, allowed.stdout), (0, 'ready\n'), allowed.stderr)
        self.assertEqual(len(list((self.root / 'usage').iterdir())), 1)
        self.assertTrue((self.root / 'usage/0/usage.json').exists())

    def test_wrapper_refuses_api_mode_even_when_called_directly(self):
        (self.root / 'api').touch()
        result = self.invoke(5, 0)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / 'started').exists())

    def test_expired_trial_does_not_start_another_model(self):
        result = self.invoke(-1, 0)
        self.assertEqual(result.returncode, 124)
        self.assertFalse((self.root / 'started').exists())
        self.assertEqual(list((self.root / 'usage').iterdir()), [])

    def test_detached_reviewer_honors_original_deadline(self):
        result = self.invoke(1, 4)
        self.assertEqual(result.returncode, 124)
        self.assertEqual(result.stdout, '')
        pid = int((self.root / 'started').read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_already_closed_builder_cannot_launch_review(self):
        (self.root / 'closed').touch()
        self.assertEqual(self.invoke(10, 0).returncode, 124)
        self.assertFalse((self.root / 'started').exists())

    def test_last_slot_is_usable_and_only_refusal_marks_the_limit(self):
        (self.root / 'review-limit').write_text('1')
        marker = self.root / 'review-limit-reached'
        self.assertEqual(self.invoke(10, 0).returncode, 0)
        self.assertFalse(marker.exists())
        pid = (self.root / 'started').read_bytes()
        refusal = self.invoke(10, 0)
        self.assertNotEqual(refusal.returncode, 0)
        self.assertIn('limit of 1', refusal.stderr)
        self.assertTrue(marker.exists())
        self.assertEqual((self.root / 'started').read_bytes(), pid)
        self.assertEqual(len(list((self.root / 'usage').iterdir())), 1)

    def test_completed_response_is_preserved(self):
        result = self.invoke(5, 0)
        self.assertEqual((result.returncode, result.stdout), (0, 'ready\n'))
        self.assertTrue((self.root / 'usage/0/usage.json').is_file())
