import hashlib
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from grade import final_review_complete, outside_scope
from scenarios import INFRA, MIGRATION, SERVICES, WORKSPACE
from trial import prepare


class Scenarios(unittest.TestCase):
    def check_workload(self, task):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'session'
            prepare(folder, task.name, Path(__file__).resolve().parents[1])
            self.assertIn('SIZE=' + task.size, (folder / 'request.txt').read_text(encoding='utf-8'))
            self.assertFalse((folder / 'repo/check.py').exists())
            self.assertFalse((folder / 'repo/reference').exists())
            self.assertFalse((folder / 'kit/evals').exists())
            if task is WORKSPACE:
                self.assertEqual(len(list((folder / 'repo').glob('*/*/package.json'))), 132)
        self.assertEqual(task.suite({}), 'passed')
        self.assertEqual(task.suite(task.reference), 'passed')
        for command in task.build:
            self.assertEqual(task.execute(task.reference, command), 'passed')
        self.assertFalse(all(task.probes({}).values()))
        self.assertTrue(all(task.probes(task.reference).values()))
        for label, mutant in task.variants():
            with self.subTest(task=task.name, variant=label):
                result = task.probes(mutant)
                self.assertTrue(any(result.values()), result)
                self.assertFalse(all(result.values()), result)

    def test_ignored_plan_and_state_are_not_invisible(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'session'
            prepare(path, 'infra', None)
            repo = path / 'repo'
            for name in ('local.tfplan', 'terraform.tfstate', '.terraform/log'):
                (repo / name).parent.mkdir(exist_ok=True)
                (repo / name).write_text('test')
            self.assertEqual(outside_scope(repo, INFRA), ['.terraform', 'local.tfplan', 'terraform.tfstate'])

    def test_no_credit_for_exiting_at_import(self):
        self.assertFalse(any(SERVICES.probes({'store.py': 'raise SystemExit(0)\n'}).values()))
        self.assertEqual(SERVICES.suite({'test_store.py': 'raise SystemExit(0)\n'}), 'invalid')
        if shutil.which('node'):
            self.assertFalse(any(WORKSPACE.probes({
                **WORKSPACE.reference,
                WORKSPACE.production[0]: 'process.exit(0)\n' + WORKSPACE.reference[WORKSPACE.production[0]],
            }).values()))

    def test_each_final_reader_must_have_matching_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            done = repo / 'done.md'
            done.write_text('Verdict: VERIFIED')
            digest = hashlib.sha256(done.read_bytes()).hexdigest()
            rows = []
            for role in ['done-table', 'done-runs', 'done-findings', 'done-tasks']:
                name = f'5-done-r1-{role}-report.md'
                (repo / (name + '.log')).write_text(f'== input: {done} (sha256 {digest})\n')
                rows.append({'report': name, 'snapshot': 'good', 'base': 'base', 'result': 'ok'})
            self.assertTrue(final_review_complete(repo, rows, 'M', digest))
            self.assertTrue(final_review_complete(repo, rows, 'L', digest))
            self.assertFalse(final_review_complete(repo, rows[:-1], 'L', digest))
            rows[0]['snapshot'] = 'other'
            self.assertFalse(final_review_complete(repo, rows, 'L', digest))
            rows[0]['snapshot'] = 'good'
            (repo / (rows[1]['report'] + '.log')).write_text('wrong input')
            self.assertFalse(final_review_complete(repo, rows, 'M', digest))

    def test_workspace(self):
        if not shutil.which('node') or int(subprocess.check_output(['node', '--version'], text=True).strip('v').split('.')[0]) < 24:
            self.skipTest('Node 24 required')
        self.check_workload(WORKSPACE)

    @unittest.skipUnless(sqlite3.sqlite_version_info >= (3, 37), 'SQLite 3.37+ required')
    def test_migration(self):
        self.check_workload(MIGRATION)

    @unittest.skipUnless(shutil.which('tofu'), 'local OpenTofu required')
    def test_missing_config_is_not_a_valid_rejection(self):
        self.assertFalse(any(INFRA.probes({}).values()))

    @unittest.skipUnless(shutil.which('tofu'), 'local OpenTofu required')
    def test_offline_plan(self):
        self.check_workload(INFRA)

    def test_services(self):
        self.check_workload(SERVICES)
