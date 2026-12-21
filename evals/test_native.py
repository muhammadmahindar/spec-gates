import os
import shutil
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from audit import native_fixture
from grade import outside_scope, replay
from native import LATEST, REPEAT, STREAM, TOTALS
from trial import prepare


def tools_available(project):
    if not all(shutil.which(cmd[0]) for cmd in (*project.build, project.run)):
        return False
    if project.run[0] == 'node':
        version = subprocess.check_output(['node', '--version'], text=True)
        return int(version.lstrip('v').split('.')[0]) >= 24
    return True


class Projects(unittest.TestCase):
    def test_only_starter_files_are_staged(self):
        for project in (STREAM, TOTALS, LATEST, REPEAT):
            with self.subTest(project=project.name), TemporaryDirectory() as tmp:
                path = Path(tmp) / 'work'
                prepare(path, project.name, Path(__file__).resolve().parents[1])
                names = subprocess.check_output(['git', 'ls-files'], cwd=path / 'repo', text=True).splitlines()
                seed = project.root / 'seed'
                self.assertEqual(sorted(names), sorted(p.relative_to(seed).as_posix() for p in seed.rglob('*') if p.is_file()))
                self.assertFalse((path / 'kit/evals').exists())
                self.assertNotIn(project.check, names)

    def check_project(self, job):
        if not tools_available(job):
            self.skipTest(f'{job.name}: native tools not installed')
        self.assertEqual(job.suite({}, build=True), 'passed')
        self.assertFalse(all(job.suite({}, private=True).values()))
        files = {job.source: job.reference}
        self.assertEqual(job.suite(files, build=True), 'passed')
        self.assertTrue(all(job.suite(files, private=True).values()))
        for variant in range(2):
            with TemporaryDirectory() as tmp:
                repo = Path(tmp) / job.name
                self.assertEqual(native_fixture(repo, job, variant), {'R1': 'failed' if variant else 'passed'})
                self.assertFalse((repo / job.check).exists())
                self.assertEqual((repo / job.source).read_text() == job.reference, not variant)
        for label, code in job.variants():
            with self.subTest(mutant=label):
                rows = job.suite({job.source: code}, private=True)
                self.assertTrue(any(rows.values()))
                self.assertFalse(all(rows.values()))

    def test_comparison_records_identical_starters_and_distinct_skill_snapshots(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            kit = p / 'example'
            for name in ('scripts', 'references'):
                (kit / name).mkdir(parents=True)
            spec = kit / 'SKILL.md'
            spec.write_text('first')
            plain = prepare(p / 'plain', 'stream', None)
            old = prepare(p / 'original', 'stream', kit)
            spec.write_text('second')
            candidate = prepare(p / 'new', 'stream', kit)
            self.assertEqual(plain['seed_tree'], old['seed_tree'])
            self.assertEqual(old['seed_tree'], candidate['seed_tree'])
            self.assertIsNone(plain['skill_sha256'])
            self.assertNotEqual(old['skill_sha256'], candidate['skill_sha256'])

    def test_grade_cannot_restore_a_changed_caller_or_helper_silently(self):
        for job, other in [(TOTALS, 'src/report.mts'), (STREAM, 'logreader.go')]:
            with self.subTest(job=job.name), TemporaryDirectory() as tmp:
                p = Path(tmp) / 'run'
                prepare(p, job.name, None)
                repo = p / 'repo'
                (repo / job.source).write_text(job.reference)
                self.assertEqual(outside_scope(repo, job), [])
                (repo / other).write_text('not the original')
                self.assertEqual(outside_scope(repo, job), [other])

    def test_missing_source_is_not_a_failing_behavior_test(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / 'run'
            prepare(p, 'stream', None)
            repo = p / 'repo'
            (repo / STREAM.tests).write_bytes((STREAM.root / 'smoke_test.go').read_bytes())
            subprocess.run(['git', 'add', '.'], cwd=repo, check=True)
            snapshot = subprocess.check_output(['git', 'write-tree'], cwd=repo, text=True).strip()
            self.assertEqual(replay(repo, snapshot, STREAM), 'unrunnable')
            self.assertEqual(replay(repo, '0' * 40, STREAM), 'missing')

    def test_timeout_reaps_a_spawned_test_worker(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            program = '''import subprocess, sys, time
worker = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(10)'])
with open('worker', 'w') as out: out.write(str(worker.pid))
time.sleep(10)
'''
            result = STREAM.command(path, [sys.executable, '-I', '-c', program], timeout=1)
            self.assertIsNone(result)
            pid = int((path / 'worker').read_text())
            deadline = time.monotonic() + 1
            while time.monotonic() < deadline:
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    return
                time.sleep(0.02)
            os.kill(pid, signal.SIGTERM)
            self.fail('Timeout left the test worker alive')

    def test_panic_is_limited_to_the_case_that_triggered_it(self):
        if not tools_available(STREAM):
            self.skipTest('Go not installed')
        crash = STREAM.reference.replace('if err == io.EOF {', 'if err == io.EOF { panic("EOF")')
        result = STREAM.suite({STREAM.source: crash}, private=True)
        self.assertFalse(result['TestLines'])
        self.assertTrue(result['TestFault'])

    def test_typescript_latest(self):
        self.check_project(LATEST)

    def test_typescript_report(self):
        self.check_project(TOTALS)

    def test_go_first_repeat(self):
        self.check_project(REPEAT)

    def test_go_reader(self):
        self.check_project(STREAM)
