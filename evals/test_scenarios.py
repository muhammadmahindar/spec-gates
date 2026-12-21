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

    def test_unittest_requires_an_assertion_not_an_import_or_runtime_error(self):
        module = 'import unittest\nclass Checks(unittest.TestCase):\n'
        failure = '    def test_value(self): self.assertEqual(1, 2)\n'
        error = '    def test_missing(self): raise RuntimeError("AssertionError")\n'
        setup = '    def setUp(self): self.fail("bad fixture")\n    def test_unused(self): pass\n'
        cleanup = '    def setUp(self): self.addCleanup(lambda: self.fail("bad fixture"))\n    def test_unused(self): pass\n'
        diagnostic = 'import sys\nprint("\\nFAIL: x\\nRan 1 test in 0.0s\\n\\nFAILED (failures=1)", file=sys.stderr)\n'
        subtest = '    def helper(self):\n        with self.subTest(item=1): self.fail()\n'
        for source, expected in [
            (module + subtest + '    def test_value(self): self.helper()\n', 'failed'),
            (module + subtest + '    def setUp(self): self.helper()\n    def test_value(self): pass\n', 'test-error'),
            (module + subtest + '    def test_value(self): self.addCleanup(self.helper)\n', 'test-error'),
            (module + cleanup, 'test-error'),
            (diagnostic + module + error, 'test-error'),
            (diagnostic + module + failure, 'failed'),
            ('import sys\nprint("Ran 1 test in 0.0s", file=sys.stderr)\nraise SystemExit(0)\n', 'invalid'),
            ('raise AssertionError("bad import")\n', 'invalid'),
            (module + setup, 'test-error'),
            (module + error, 'test-error'),
            (module + failure + error, 'test-error'),
            (module + failure, 'failed'),
            ('print("module output")\n' + module + failure, 'failed'),
            (module + failure.replace('self.assertEqual', 'print("test output"); self.assertEqual'), 'failed'),
            ('print("FAILED (failures=1)")\n' + module + failure + error, 'test-error'),
        ]:
            with self.subTest(source=source):
                self.assertEqual(MIGRATION.suite({'test_upgrade.py': source}), expected)

    def test_node_requires_an_assertion_not_a_load_or_runtime_error(self):
        if not shutil.which('node') or int(subprocess.check_output(['node', '--version'], text=True).strip('v').split('.')[0]) < 24:
            self.skipTest('Node 24 required')
        module = "import test from 'node:test'\nimport assert from 'node:assert/strict'\n"
        failure = "test('value', () => assert.equal(1, 2))\n"
        error = "test('missing', () => { throw new Error('ERR_ASSERTION') })\n"
        setup = "import { before } from 'node:test'\nbefore(() => assert.equal(1, 2))\n"
        multiline = "test('broken', () => { throw Error(`error output\ncode: 'ERR_ASSERTION'\nother text`) })\n"
        nested = "import { describe } from 'node:test'\ndescribe('suite', () => {\n" + failure + '})\n'
        parent = "test('outer', async t => { await t.test('inner', () => { %s }) })\n"
        todo = "test('later', {todo: true}, () => assert.equal(3, 4))\n"
        for source, expected in [
            (module + failure + todo, 'failed'),
            (module + error + todo, 'test-error'),
            (module + "console.log('fail 1')\n" + failure + error, 'test-error'),
            (module + "console.error('fail 1')\n" + failure + error, 'test-error'),
            (module + parent % 'assert.equal(1, 2)', 'failed'),
            (module + parent % "throw new Error('not an assertion')", 'test-error'),
            (module + parent % 'assert.equal(1, 2)' + error, 'test-error'),
            ("throw new Error('AssertionError in setup')\n", 'invalid'),
            (module + setup + failure, 'test-error'),
            (module + multiline, 'test-error'),
            (module + error, 'test-error'),
            (module + error + failure, 'test-error'),
            (module + failure, 'failed'),
            (module + nested, 'failed'),
        ]:
            with self.subTest(source=source):
                self.assertEqual(WORKSPACE.suite({WORKSPACE.tests[0]: source}), expected)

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
