import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from test_engine import DESIGN, PROJECT, REQUEST, STUB


ROOT = Path(__file__).resolve().parents[1]


class Session(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='native skill ')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.skill = self.root / '.claude/skills/spec-gates'
        self.skill.mkdir(parents=True)
        for name in ('scripts', 'references'):
            shutil.copytree(ROOT / name, self.skill / name, ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copyfile(ROOT / 'SKILL.md', self.skill / 'SKILL.md')
        self.driver = self.skill / 'scripts/session.py'
        self.old = self.root / 'claude'
        self.old.write_text('#!/bin/sh\ntouch "' + str(self.root / 'external') + '"\nexit 91\n')
        self.old.chmod(0o700)
        self.stub = self.root / 'answer'
        self.stub.write_text(STUB)
        (self.root / 'reply').write_text('pass')
        self.env = dict(HOME=str(self.root), PATH=os.pathsep.join((str(self.root), os.path.dirname(sys.executable), os.defpath)),
                        TMPDIR=str(self.root), LANG='C', GOLDFISH_CMD=str(self.old), GOLDFISH_SETTINGS='unused')
        self.call('git', 'init', '-q')
        (self.repo / 'CONTRIBUTING.md').write_text('Pure library.\n')
        (self.repo / 'lib.py').write_text('def total(x, y):\n    return x + y\n')
        (self.repo / 'test_lib.py').write_text('import unittest, lib\nclass Tests(unittest.TestCase):\n    def test_old(self): self.assertEqual(lib.total(3, 2), 5)\n')
        self.folder = self.repo / 'specs/001-signed'
        self.records = self.folder / 'reviews'
        self.jobs = set()

    def call(self, *args, data=None, ok=True, cwd=None):
        p = subprocess.run(args, input=data, cwd=cwd or self.repo, env=self.env, capture_output=True, text=True, timeout=25)
        self.assertEqual(p.returncode == 0, ok, (p.stdout[-500:], p.stderr[-500:]))
        return p.stdout + p.stderr

    def driver_call(self, *args, **kwargs):
        return self.call(sys.executable, '-I', self.driver, *args, **kwargs)

    def start(self, *args):
        p = subprocess.Popen([sys.executable, '-I', self.driver, *args], cwd=self.repo, env=self.env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(self.finish, p)
        return p

    def finish(self, p):
        if p.poll() is None:
            self.driver_call('abort')
            p.communicate(timeout=12)

    def next_jobs(self, p):
        end = time.monotonic() + 40
        while time.monotonic() < end:
            if p.poll() is not None:
                return []
            result = json.loads(self.driver_call('next'))
            if result['state'] == 'REVIEW':
                return result['jobs']
            self.assertIn(result['state'], ('WAIT', 'IDLE'))
            time.sleep(0.05)
        self.fail('No bounded handoff or exit')

    def answer(self, job):
        key = job['id']
        self.assertNotIn(key, self.jobs)
        self.jobs.add(key)
        repo = Path(job['repo'])
        self.assertNotEqual(repo, self.repo)
        self.assertEqual(Path(job['brief']).parent, repo.parent)
        self.assertIn(str(repo), job['prompt'])
        self.assertNotIn(REQUEST, job['prompt'])
        self.assertNotIn(str(self.repo), job['prompt'])
        self.assertFalse(list(repo.glob('specs/*/reviews')))
        self.assertFalse(list(repo.glob('specs/*/status.md')))
        self.assertFalse(list(repo.glob('specs/*/done.md')))
        brief = Path(job['brief']).read_text(encoding='utf-8')
        answer = self.call(sys.executable, '-I', self.stub, data=brief, cwd=repo)
        submit = repo.parent / 'session.py'
        self.assertIn(str(submit), job['prompt'])
        self.assertEqual(submit.read_bytes(), self.driver.read_bytes())
        self.call(sys.executable, '-I', submit, 'reply', job['ticket'], data=answer, cwd=repo)

    def step(self, *args):
        p = self.start(*args)
        for _ in range(75):
            jobs = self.next_jobs(p)
            if not jobs:
                break
            for job in jobs:
                self.answer(job)
        output = p.communicate(timeout=12)[0]
        self.assertEqual(p.returncode, 0, output)
        self.assertFalse((self.root / 'external').exists())
        return output

    def test_clean_install_to_verified_without_cli_or_configuration(self):
        del self.env['GOLDFISH_CMD'], self.env['GOLDFISH_SETTINGS']
        self.assertIn('ready', self.step('init', 'signed', '--request', REQUEST, '--decide', 'auto', '--jobs', '2'))
        (self.folder.parent / 'project.json').write_text(json.dumps(PROJECT))
        self.assertIn('design.json', self.step('run', '001-signed'))
        (self.records / 'design.json').write_text(json.dumps(DESIGN))
        self.assertIn('RED T1', self.step('run', '001-signed'))
        with (self.repo / 'lib.py').open('a') as f:
            f.write('def add(x, y):\n    raise NotImplementedError\n')
        with (self.repo / 'test_lib.py').open('a') as f:
            f.write('    def test_new(self): self.assertEqual(lib.add(-5, 3), -2)\n')
        self.assertIn('BUILD T1', self.step('run', '001-signed'))
        path = self.repo / 'lib.py'
        path.write_text(path.read_text().replace('raise NotImplementedError', 'return total(x, y)'))
        (self.records / 'T1.json').write_text(json.dumps([['lib.py', 'return total(x, y)', 'return abs(total(x, y))']]))
        self.assertIn('VERIFIED', self.step('run', '001-signed'))
        self.assertIn('VERIFIED', self.driver_call('verify', '001-signed'))
        self.assertEqual(len(self.jobs), 17)
        self.assertEqual(len((self.records / 'goldfish-runs.tsv').read_bytes().splitlines()), 18)
        self.assertFalse(list(self.root.glob('goldfish.*')))
        self.assertFalse((self.root / 'external').exists())

    def test_host_routes_use_native_review_without_a_cli(self):
        for name in ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL', 'ANTHROPIC_PROFILE',
                     'ANTHROPIC_FEDERATION_RULE_ID', 'CLAUDE_CODE_USE_BEDROCK', 'CLAUDE_CODE_USE_ANTHROPIC_AWS',
                     'CLAUDE_CODE_USE_VERTEX', 'CLAUDE_CODE_USE_FOUNDRY'):
            with self.subTest(route=name), patch.dict(self.env, {name: '1'}):
                before = len(self.jobs)
                self.assertIn('ready', self.step('init', 'signed', '--request', REQUEST))
                self.assertEqual(len(self.jobs), before + 1)

    def test_one_shot_handoffs_and_stopped_reviewer(self):
        started = self.start('init', 'signed', '--request', REQUEST)
        job, = self.next_jobs(started)
        self.assertIn('already active', self.driver_call('init', 'other', '--request', REQUEST, ok=False))
        def submit(ticket):
            return [sys.executable, '-I', Path(job['repo']).parent / 'session.py', 'reply', ticket]
        self.call(*submit(job['ticket'] + '0'), data='ready\nEND OF REVIEW\n', ok=False, cwd=job['repo'])
        self.call(*submit(job['ticket']), data='not ready\nEND OF REVIEW\n', cwd=job['repo'])
        self.driver_call('reply', job['ticket'], data='ready\nEND OF REVIEW\n', ok=False)
        started.communicate(timeout=15)
        self.assertNotEqual(started.returncode, 0)
        self.assertIn('not-ready', (self.records / 'goldfish-runs.tsv').read_text())
        self.assertFalse((self.root / 'external').exists())
        self.assertEqual(json.loads(self.driver_call('next'))['state'], 'IDLE')

    def test_parallel_reviews_are_disjoint_and_cannot_change_transport(self):
        self.step('init', 'signed', '--request', REQUEST, '--decide', 'auto', '--jobs', '2')
        (self.folder.parent / 'project.json').write_text(json.dumps(PROJECT))
        self.step('run', '001-signed')
        (self.records / 'design.json').write_text(json.dumps(DESIGN))
        raw = self.call(sys.executable, self.driver.with_name('engine.py'), 'run', '001-signed', ok=False)
        self.assertIn('review transport', raw)
        self.assertFalse((self.root / 'external').exists())
        p = self.start('run', '001-signed', '--batch', '2')
        jobs = self.next_jobs(p)
        if len(jobs) == 1:
            jobs.extend(self.next_jobs(p))
        self.assertEqual(len(jobs), 2)
        self.assertNotEqual(jobs[0]['repo'], jobs[1]['repo'])
        (Path(jobs[0]['repo']) / 'review-local').write_text('private')
        self.assertFalse((Path(jobs[1]['repo']) / 'review-local').exists())
        self.assertFalse((self.repo / 'review-local').exists())
        for job in reversed(jobs):
            self.answer(job)
        self.assertIn('CONTINUE', p.communicate(timeout=15)[0])
        self.assertEqual(p.returncode, 0)
        self.assertIn('RED T1', self.step('run', '001-signed'))
        self.assertEqual(len(self.jobs), 12)

    def test_gateway_keeps_host_settings_out_of_reviews_and_requires_approval(self):
        route = 'https://review-route.invalid'
        self.env.update(ANTHROPIC_BASE_URL=route, ANTHROPIC_AUTH_TOKEN='fixture', CLAUDE_CONFIG_DIR=str(self.root / 'host'))
        self.step('init', 'signed', '--request', REQUEST)
        setup = 'test -z "${ANTHROPIC_BASE_URL-}${ANTHROPIC_AUTH_TOKEN-}${CLAUDE_CONFIG_DIR-}"'
        (self.folder.parent / 'project.json').write_text(json.dumps(dict(PROJECT, setup=setup)))
        message = self.step('run', '001-signed')
        self.assertIn('APPROVAL', message)
        self.assertIn('APPROVAL', self.step('run', '001-signed'))
        self.assertEqual(len(self.jobs), 2)
        self.driver_call('verify', '001-signed', ok=False)
        decision = message.split('APPROVAL ')[-1].split(':')[0]
        self.assertIn('design.json', self.driver_call('approve', '001-signed', '--for', decision, '--answer', 'yes'))
        self.assertFalse((self.root / 'external').exists())
        for path in self.records.iterdir():
            self.assertNotIn(route.encode(), path.read_bytes())
        log = (self.records / '0-ready-report.md.log').read_text()
        for name in ('ANTHROPIC_BASE_URL', 'ANTHROPIC_AUTH_TOKEN', 'CLAUDE_CONFIG_DIR'):
            self.assertNotIn(name, log)

    def test_fix_gets_a_second_blind_round_and_targeted_recheck(self):
        self.step('init', 'signed', '--request', REQUEST, '--decide', 'auto', '--jobs', '2')
        (self.folder.parent / 'project.json').write_text(json.dumps(PROJECT))
        self.step('run', '001-signed')
        (self.records / 'design.json').write_text(json.dumps(DESIGN))
        (self.root / 'reply').write_text('major')
        self.assertIn('FIX PLAN', self.step('run', '001-signed'))
        (self.root / 'reply').write_text('pass')
        (self.records / 'design.json').write_text(json.dumps(dict(DESIGN, design='Use total and preserve the existing call.')))
        self.assertIn('RED T1', self.step('run', '001-signed'))
        self.assertEqual(len(self.jobs), 18)
        self.assertTrue((self.records / '1-combined-r2-fix-recheck-scope-report.md').exists())
        self.assertNotIn('r1-scope', (self.records / '1-combined-r2-scope-brief.md').read_text())

    def test_readers_cannot_steal_work_from_another_host_session(self):
        self.env['CLAUDE_PID'] = '1001'
        p = self.start('init', 'signed', '--request', REQUEST)
        deadline = time.monotonic() + 8
        while not list((self.repo / '.git').glob('sg-session-*/*.json')) and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue(list((self.repo / '.git').glob('sg-session-*/*.json')))
        self.env['CLAUDE_PID'] = '1002'
        try:
            self.assertEqual(json.loads(self.driver_call('next'))['state'], 'IDLE')
            self.driver_call('abort')
        finally:
            self.env['CLAUDE_PID'] = '1001'
        job, = self.next_jobs(p)
        self.answer(job)
        self.assertIn('ready', p.communicate(timeout=12)[0])
        self.assertEqual(p.returncode, 0)

    def test_losing_the_host_stops_an_outstanding_reviewer(self):
        p = self.start('init', 'signed', '--request', REQUEST)
        job, = self.next_jobs(p)
        p.kill()
        p.communicate(timeout=12)
        self.assertNotEqual(p.returncode, 0)
        self.assertFalse(Path(job['ticket']).exists())
        self.assertIn('session-stopped', (self.records / 'goldfish-runs.tsv').read_text())
        self.assertEqual(json.loads(self.driver_call('next'))['state'], 'IDLE')
        self.assertFalse((self.root / 'external').exists())

    def test_abort_cannot_become_a_pass_or_fall_back(self):
        self.env['ANTHROPIC_BASE_URL'] = 'https://review-route.invalid'
        p = self.start('init', 'signed', '--request', REQUEST)
        jobs = self.next_jobs(p)
        self.assertEqual(len(jobs), 1)
        job, = jobs
        self.assertNotIn(self.env['ANTHROPIC_BASE_URL'], json.dumps(job))
        self.driver_call('abort')
        p.communicate(timeout=15)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('session-stopped', (self.records / 'goldfish-runs.tsv').read_text())
        self.driver_call('reply', job['ticket'], data='ready\nEND OF REVIEW\n', ok=False)
        self.assertFalse((self.root / 'external').exists())
