import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


KIT = Path(__file__).resolve().parents[1]
CLI = KIT / 'scripts' / 'engine.py'
REQUEST = 'Allow signed totals.'
PROJECT = {
    'rules': ['Use the existing library and tests.'],
    'sources': ['CONTRIBUTING.md'],
    'commands': {'build': 'python3 -m py_compile lib.py', 'test': 'python3 -m unittest -v', 'version': 'python3 -V'},
    'sample': [['lib.py', 'return x + y', 'return x - y']],
}
DESIGN = {
    'goal': 'Users can add signed values, instead of only getting their magnitude.',
    'limits': 'Valid integers only.', 'assumptions': [],
    'stories': [{'id': 'S1', 'goal': 'Show signed totals for adjustments.', 'scenarios': {'S1.1': 'Given -5 and 3, when added, then -2.'}}],
    'requirements': {'R1': 'Return a signed sum; check -5 plus 3 gives -2.'},
    'success': {'SC1': 'Exact result on all chosen positive and negative cases.'},
    'context': 'Pure local library. Standard library only.',
    'design': 'In lib.py expose add(x,y), reuse total. There are no new errors.',
    'alternative': 'Avoid duplicating arithmetic.', 'quickstart': 'python3 -c "import lib; print(lib.add(-5,3))" prints -2.',
    'lifecycle': 'Undo by reverting. No deployment or data. No rule exceptions.',
    'risks': 'Signed arguments, zero and boundaries apply; no external services or UI.',
    'cases': {'C1': {'covers': ['R1', 'S1.1', 'SC1'], 'check': 'Unit: -5,3 gives -2.'}},
    'tasks': [{'id': 'T1', 'goal': 'Expose signed addition', 'cases': ['C1'], 'tests': ['test_lib.py'], 'files': ['lib.py'], 'depends': []}],
}
STUB = '''#!/usr/bin/env python3
import json,sys
from pathlib import Path
base = Path(__file__).parent
text = sys.stdin.buffer.read().decode('utf-8')
mode = (base/'reply').read_text(encoding='utf-8').strip()
if text.startswith('Reply with two lines:'):
    print('ready')
else:
    item=json.loads(text.split('RECEIPT CONTRACT: ')[-1].splitlines()[0])
    reply={'verdict':'PASS','evidence':'Independent proof here','findings':[]}
    if item.get('paraphrase'): reply['paraphrase']='A precise signed total.'
    if item.get('check'): reply['comparison']='MATCHES'
    if 'rows' in item:
        reply['rows']={k:['passed','Case C1 passed with -2'] for k in item['rows']}
        reply['build']=reply['tests']='passed'
    for key in ['fixes','claims']:
        if key in item: reply[key]={x:'resolved' if key=='fixes' else 'valid' for x in item[key]}
    if mode=='major' and item['role']=='scope':
        reply.update(verdict='FIX',findings=[{'severity':'major','where':'plan','problem':'missing constraint','evidence':'no fixture'}])
    if mode=='bad': reply={'verdict':'PASS'}
    if mode=='partial' and 'fixes' in reply: reply['fixes']={k:'partly resolved' for k in item['fixes']}
    if mode=='diverge' and item.get('check')=='spec-comprehension': reply['comparison']='DIFFERS'
    if mode=='contradiction' and item['role']=='scope':
        reply['findings']=[{'severity':'major','where':'spec','problem':'hidden gap','evidence':'R1'}]
    if 'claims' in item and not item['claims']: reply['claims']=[]
    if 'survivors' in item: reply['survivors']={}
    if mode=='late' and item['role']=='requirement-audit': reply['survivors']={'S1':'Swap total(x, y) argument order: tests passed.'}
    if mode=='finalsurvivor' and item['role']=='done-table': reply['survivors']={'S1':'Unexpected unreviewed change'}
    if mode=='supplement' and item['role']=='correctness':reply['survivors']={'S1':'Edit total(x, y) to total(y, x), test still passes.'}
    if mode=='reject-final-task' and item['role']=='done-tasks':
        reply.update(verdict='FIX',findings=[{'severity':'blocker','where':'proof','problem':'one gate is missing','evidence':'independent task check'}])
    if mode=='stop': reply['verdict']='STOP'
    if mode=='gap' and 'rows' in reply: reply['rows'].pop('R1')
    if mode=='conflict' and 'rows' in reply and not (base/'once').exists():
        (base/'once').touch()
        reply['rows']['R1']=['failed','A counterexample was found']
        reply['rows'].pop('SC1')
    if mode=='unproven' and 'rows' in reply: reply['rows']['R1']=['not shown','Missing proof']
    if mode=='invalid' and 'claims' in reply: reply['claims']={x:'invalid' for x in item['claims']}
    print(json.dumps(reply))
print('END OF REVIEW')
'''


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='engine trial ')
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.repo = self.path / 'repo'
        self.repo.mkdir()
        subprocess.run(['git', 'init', '-q'], cwd=self.repo, check=True)
        self.stub = self.path / 'reviewer'
        self.stub.write_text(STUB)
        self.stub.chmod(0o700)
        self.mode('pass')
        (self.repo / 'CONTRIBUTING.md').write_text('Pure library.\n')
        (self.repo / 'lib.py').write_text('def total(x, y):\n    return x + y\n')
        (self.repo / 'test_lib.py').write_text('import unittest, lib\nclass Tests(unittest.TestCase):\n    def test_old(self): self.assertEqual(lib.total(3, 2), 5)\n')
        self.project = self.repo / 'specs/project.json'
        self.change = self.project.parent / '001-signed'
        self.records = self.change / 'reviews'

    def mode(self, reply):
        (self.path / 'reply').write_text(reply)

    def invoke(self, *cmd, ok=True):
        result = subprocess.run([sys.executable, CLI, *cmd], cwd=self.repo, env=dict(os.environ, GOLDFISH_CMD=str(self.stub), GOLDFISH_SETTINGS='', SPEC_DIR='specs'), capture_output=True, encoding='utf-8', timeout=150)
        self.assertEqual(result.returncode == 0, ok, (result.stdout[-800:], result.stderr[-800:]))
        return result.stdout + result.stderr

    def start(self, mode='auto'):
        self.invoke('init', 'signed', '--request', REQUEST, '--decide', mode, '--jobs', '2')
        self.project.write_text(json.dumps(PROJECT))

    def step(self, ok=True):
        return self.invoke('run', self.change.name, ok=ok)

    def design(self):
        (self.records / 'design.json').write_text(json.dumps(DESIGN))

    def red(self):
        with (self.repo / 'lib.py').open('a') as f:
            f.write('def add(x, y):\n    raise NotImplementedError\n')
        with (self.repo / 'test_lib.py').open('a') as f:
            f.write('    def test_new(self): self.assertEqual(lib.add(-5,3),-2)\n')

    def green(self):
        path = self.repo / 'lib.py'
        path.write_text(path.read_text(encoding='utf-8').replace('raise NotImplementedError', 'return total(x, y)'))
        (self.records / 'T1.json').write_text(json.dumps([['lib.py', 'return total(x, y)', 'return abs(total(x, y))']]))

    def test_closed_record_and_later_drift(self):
        self.start()
        self.assertIn('design.json', self.step())
        self.design()
        self.assertIn('RED', self.step())
        self.red()
        self.assertIn('BUILD', self.step())
        self.green()
        self.assertIn('VERIFIED', self.step())
        self.assertIn('VERIFIED', self.invoke('verify', self.change.name))
        ledger = (self.records / 'goldfish-runs.tsv').read_text(encoding='utf-8')
        self.assertEqual(len(ledger.splitlines())-1, 17)
        self.assertIn('| 5-done |', (self.change / 'status.md').read_text(encoding='utf-8'))
        mutations = self.records / 'T1.json'
        original = mutations.read_bytes()
        mutations.write_text('[]')
        self.assertIn('changed evidence', self.invoke('verify', self.change.name, ok=False))
        mutations.write_bytes(original)
        with (self.repo / 'lib.py').open('a') as f:
            f.write('extra = 1\n')
        self.assertIn('changed', self.invoke('verify', self.change.name, ok=False))

    def test_two_ordered_tasks_in_mixed_mode(self):
        self.start('mixed')

        def grant(message):
            key = message.split('APPROVAL ')[-1].split(':')[0]
            return self.invoke('approve', self.change.name, '--for', key, '--answer', 'yes')

        self.assertIn('design.json', grant(self.step()))
        data = json.loads(json.dumps(DESIGN))
        data['requirements']['R2'] = 'Subtract signed integers, including -3 minus 1.'
        data['cases']['C2'] = {'covers': ['R2'], 'check': 'subtract(-3, 1) is -4'}
        data['tasks'].append(dict(data['tasks'][0], id='T2', goal='Subtract', cases=['C2'], depends=['T1']))
        self.design_path(data)
        self.assertIn('confirmation', grant(self.step()))
        self.assertIn('RED T1', grant(self.step()))
        self.red()
        self.step()
        self.green()
        self.assertIn('RED T2', self.step())
        with (self.repo / 'lib.py').open('a') as f:
            f.write('def subtract(x, y):\n    raise NotImplementedError\n')
        with (self.repo / 'test_lib.py').open('a') as f:
            f.write('    def test_second(self): self.assertEqual(lib.subtract(-3,1),-4)\n')
        self.assertIn('BUILD T2', self.step())
        lib = self.repo / 'lib.py'
        lib.write_text(lib.read_text(encoding='utf-8').replace('raise NotImplementedError','return x - y'))
        (self.records / 'T2.json').write_text(json.dumps([['lib.py','return x - y','return x + y']]))
        self.assertIn('VERIFIED', self.step())
        self.assertIn('VERIFIED', self.invoke('verify', self.change.name))
        status = (self.change / 'status.md').read_text(encoding='utf-8')
        first, second = [line.split('|') for line in status.splitlines() if line.startswith(('| T1 |', '| T2 |'))]
        self.assertEqual(first[4], second[2])
        self.assertEqual(status.count('by user:'), 3)
        self.assertFalse(any(self.records.glob('*paraphrase*')))

    def test_large_planning_batches_resume_without_repeating_or_skipping_readers(self):
        self.invoke('init', 'signed', '--request', REQUEST, '--decide', 'auto', '--size', 'L', '--jobs', '3')
        self.project.write_text(json.dumps(dict(PROJECT, proofs={'contract': 'python3 -m unittest -v'})))
        self.step()
        data = json.loads(json.dumps(DESIGN))
        data['tasks'][0]['proofs'] = ['contract']
        self.design_path(data)
        ledger = self.records / 'goldfish-runs.tsv'
        while True:
            before = ledger.read_bytes()
            message = self.invoke('run', self.change.name, '--batch', '4')
            after = ledger.read_bytes()
            self.assertTrue(after.startswith(before))
            self.assertIn(len(after.splitlines()) - len(before.splitlines()), range(1, 5))
            if 'CONTINUE' not in message:
                self.assertIn('RED', message)
                break
            self.invoke('verify', self.change.name, ok=False)
        self.assertEqual(len(after.splitlines()) - 1, 32)
        self.assertEqual(len(list(self.records.glob('1-combined-r*-gate.md'))), 2)

    def test_batch_rejects_changed_inputs(self):
        self.start()
        self.step()
        self.design()
        self.assertIn('CONTINUE', self.invoke('run', self.change.name, '--batch', '1'))
        self.assertIn('CONTINUE', self.invoke('status', self.change.name))
        self.design_path(dict(DESIGN, goal='Different'))
        self.assertIn('design changed', self.step(ok=False))

    def test_mixed_cannot_enter_red_without_approval(self):
        self.start('mixed')
        self.step()
        self.design()
        self.assertIn('APPROVAL', self.step())
        self.assertIn('APPROVAL', self.step())
        self.invoke('approve', self.change.name, '--for', 'wrong', '--answer', 'yes', ok=False)
        self.assertFalse(any(self.records.glob('4a-*')))

    def test_truncated_success_does_not_advance(self):
        self.start()
        self.mode('bad')
        self.step(ok=False)
        self.assertFalse(any(self.records.glob('1-combined*')))

    def test_changed_rules_and_tampered_proof_block_progress(self):
        self.start()
        self.step()
        self.design()
        self.project.write_text(json.dumps(dict(PROJECT, rules=['different'])))
        self.step(ok=False)
        self.project.write_text(json.dumps(PROJECT))
        next(self.records.glob('0-rules-*-report.md')).write_text('NO FINDINGS\nEND OF REVIEW\n')
        self.step(ok=False)
        self.assertFalse(any(self.records.glob('1-combined*')))

    def test_medium_release_evidence_and_split_lenses(self):
        self.invoke('init', 'signed', '--request', REQUEST, '--decide', 'auto', '--size', 'M', '--jobs', '3')
        self.project.write_text(json.dumps(dict(PROJECT, proofs={'contract': 'python3 -m unittest -v'}, parallel=True)))
        self.step()
        self.design()
        self.assertIn('proof', self.step(ok=False))
        data = json.loads(json.dumps(DESIGN))
        data['tasks'][0]['proofs'] = ['contract']
        self.design_path(data)
        self.assertIn('RED', self.step())
        self.red()
        self.assertIn('BUILD', self.step())
        self.green()
        self.assertIn('VERIFIED', self.step())
        self.assertIn('Size: M', (self.change / 'status.md').read_text(encoding='utf-8'))
        self.assertIn('[proof:contract]', next(self.records.glob('4b-*-output.txt')).read_text(encoding='utf-8'))
        self.assertIn('[proof:contract]', next(self.records.glob('5-audit-*-proofs.txt')).read_text(encoding='utf-8'))
        self.assertIn('contract: reviews/5-audit-r1-proofs.txt', (self.change / 'done.md').read_text(encoding='utf-8'))
        for brief in self.records.glob('5-done-*-brief.md'):
            self.assertIn('.goldfish-inputs/5-audit-r1-proofs.txt', brief.read_text(encoding='utf-8'))
        self.assertIn('VERIFIED', self.invoke('verify', self.change.name))
        (self.records / '5-audit-r1-proofs.txt').write_text('replacement proof')
        self.assertIn('changed evidence', self.invoke('verify', self.change.name, ok=False))
        for stem in ('1-combined-r1-coverage', '4a-T1-r1-test-quality', '4b-T1-r1-tests-and-mutation', '5-done-r1-done-runs'):
            self.assertTrue((self.records / (stem+'-report.md')).is_file(), stem)

    def test_large_change_one_final_reader_veto_blocks_closure(self):
        self.invoke('init', 'signed', '--request', REQUEST, '--decide', 'auto', '--size', 'L', '--jobs', '3')
        self.project.write_text(json.dumps(dict(PROJECT, proofs={'contract': 'python3 -m unittest -v'}, parallel=True)))
        self.step()
        data = json.loads(json.dumps(DESIGN))
        data['tasks'][0]['proofs'] = ['contract']
        self.design_path(data)
        self.assertIn('RED', self.step())
        self.red()
        self.assertIn('BUILD', self.step())
        self.green()
        self.mode('reject-final-task')
        self.assertIn('STOP', self.step())
        self.assertEqual(len((self.records / 'goldfish-runs.tsv').read_text(encoding='utf-8').splitlines()) - 1, 44)
        self.invoke('verify', self.change.name, ok=False)

    def test_failed_project_proof_stops_a_green_suite(self):
        self.invoke('init', 'signed', '--request', REQUEST, '--decide', 'auto', '--size', 'M')
        self.project.write_text(json.dumps(dict(PROJECT, proofs={'rollback': 'exit 7'})))
        self.step()
        data = json.loads(json.dumps(DESIGN))
        data['tasks'][0]['proofs'] = ['rollback']
        self.design_path(data)
        self.step()
        self.red()
        self.step()
        self.green()
        self.assertIn('rollback', self.step(ok=False))
        self.assertFalse(any(self.records.glob('4b-*-report.md')))
        self.invoke('verify', self.change.name, ok=False)

    def test_release_check_that_only_fails_at_the_final_audit_stops_closure(self):
        self.invoke('init', 'signed', '--request', REQUEST, '--decide', 'auto', '--size', 'M')
        blocker = self.path / 'first-run'
        command = f'test ! -e "{blocker}" && touch "{blocker}" && printf tested'
        self.project.write_text(json.dumps(dict(PROJECT, proofs={'contract': command})))
        self.step()
        data = json.loads(json.dumps(DESIGN))
        data['tasks'][0]['proofs'] = ['contract']
        self.design_path(data)
        self.step()
        self.red()
        self.step()
        self.green()
        self.assertIn('proof:contract', self.step(ok=False))
        self.assertTrue(any(self.records.glob('4b-*-report.md')))
        self.assertFalse(any(self.records.glob('5-done-*-report.md')))
        self.invoke('verify', self.change.name, ok=False)

    def test_clean_baseline_reuses_only_identical_state(self):
        self.start()
        self.step()
        self.invoke('init', 'second', '--request', 'Next', '--decide', 'auto')
        self.assertIn('reused', self.invoke('run', '002-second'))
        (self.repo / 'other.txt').write_text('change')
        self.invoke('init', 'third', '--request', 'Third', '--decide', 'auto')
        self.assertNotIn('reused', self.invoke('run', '003-third'))

    def test_red_must_fail_and_invalid_mutation_is_recoverable(self):
        self.start()
        self.step()
        self.design()
        self.step()
        with (self.repo / 'test_lib.py').open('a') as f:
            f.write('\n')
        self.assertIn('expected failing red', self.step(ok=False))
        self.red()
        self.step()
        self.green()
        path = self.records / 'T1.json'
        good = path.read_bytes()
        path.write_text('[["lib.py","unknown expression","no"]]')
        self.assertIn('exactly one', self.step(ok=False))
        path.write_bytes(good)
        self.mode('supplement')
        self.assertIn('VERIFIED', self.step())
        self.assertTrue(list(self.records.glob('*claim-check-report.md')))
        self.assertTrue(list(self.records.glob('*take2-output.txt')))
        (self.change / 'done.md').write_text('Override')
        self.invoke('verify', self.change.name, ok=False)

    def test_invalid_claim_blocks_and_a_new_claim_gets_rechecked(self):
        self.start()
        self.step()
        self.design()
        self.step()
        self.red()
        self.step()
        self.green()
        edits = self.records / 'T1.json'
        edits.write_text(json.dumps([['lib.py', 'return total(x, y)', 'return total(y, x)', 'unsupported']]))
        self.mode('invalid')
        self.assertIn('FIX BUILD', self.step())
        self.step(ok=False)
        self.mode('pass')
        edits.write_text(json.dumps([['lib.py', 'return total(x, y)', 'return total(y, x)', 'integer addition commutes']]))
        self.assertIn('VERIFIED', self.step())
        self.assertTrue((self.records / '4b-T1-r2-fix-recheck-correctness-report.md').is_file())

    def test_audit_discovery_requires_a_separate_checker(self):
        self.start()
        self.step()
        self.design()
        self.step()
        self.red()
        self.step()
        self.green()
        self.mode('late')
        self.assertIn('VERIFIED', self.step())
        checks = list(self.records.glob('5-audit-*-claim-check-report.md'))
        self.assertEqual(len(checks), 1)
        answer = json.loads(checks[0].read_text(encoding='utf-8').splitlines()[0])
        self.assertEqual(answer['claims'], {'1-S1': 'valid'})

    def test_new_survivor_in_final_review_cannot_close_record(self):
        self.start()
        self.step()
        self.design()
        self.step()
        self.red()
        self.step()
        self.green()
        self.mode('finalsurvivor')
        self.assertIn('STOP', self.step())
        self.invoke('verify', self.change.name, ok=False)

    def test_malformed_audit_cannot_be_verified(self):
        self.start()
        self.step()
        self.design()
        self.step()
        self.red()
        self.step()
        self.green()
        self.mode('gap')
        self.assertIn('both attempts unusable', self.step(ok=False))
        self.invoke('verify', self.change.name, ok=False)

    def test_retry_must_not_erase_a_failed_audit_row(self):
        self.start()
        self.step()
        self.design()
        self.step()
        self.red()
        self.step()
        self.green()
        self.mode('conflict')
        self.assertIn('FAILED', self.step())
        self.assertIn('A counterexample was found', (self.change / 'done.md').read_text(encoding='utf-8'))

    def test_missing_core_proof_is_failed(self):
        self.start()
        self.step()
        self.design()
        self.step()
        self.red()
        self.step()
        self.green()
        self.mode('unproven')
        self.assertIn('FAILED', self.step())
        self.assertNotIn('VERIFIED', (self.change / 'done.md').read_text(encoding='utf-8'))
        self.assertIn('FAILED', self.invoke('verify', self.change.name, ok=False))

    def test_partial_fix_requires_fresh_recheck_and_cannot_pass(self):
        self.start()
        self.step()
        self.design()
        self.mode('contradiction')
        self.assertIn('FIX PLAN', self.step())
        change = json.loads(json.dumps(DESIGN))
        change['design'] += ' Existing constraints are retained.'
        self.design_path(change)
        self.mode('partial')
        self.assertIn('FIX PLAN', self.step())
        fresh = self.records / '1-combined-r2-scope-brief.md'
        again = self.records / '1-combined-r2-fix-recheck-scope-brief.md'
        self.assertNotIn('r1-scope', fresh.read_text(encoding='utf-8'))
        self.assertIn('r1-scope', again.read_text(encoding='utf-8'))
        self.assertFalse(any(self.records.glob('4a-*')))
        change['design'] += ' Reuse the existing function.'
        self.design_path(change)
        self.mode('pass')
        self.assertIn('RED', self.step())
        self.assertTrue(any(self.records.glob('1-combined-r4-*')))

    def design_path(self, data):
        (self.records / 'design.json').write_text(json.dumps(data))

    def test_initial_baseline_requires_specific_owner_approval(self):
        self.start()
        self.project.write_text(json.dumps(dict(PROJECT, sample=[['lib.py', 'return x + y', 'return y + x']])))
        msg = self.step()
        self.assertIn('APPROVAL', msg)
        decision = msg.split('APPROVAL ')[-1].split(':')[0]
        self.invoke('approve', self.change.name, '--for', decision, '--answer', 'no', ok=False)
        self.invoke('approve', self.change.name, '--for', decision, '--answer', 'yes')
        self.invoke('approve', self.change.name, '--for', decision, '--answer', 'yes', ok=False)
        self.assertIn('design.json', self.step())

    def test_no_approval_after_changed_pinned_output(self):
        self.start()
        self.project.write_text(json.dumps(dict(PROJECT, sample=[['lib.py', 'return x + y', 'return y + x']])))
        msg = self.step()
        decision = msg.split('APPROVAL ')[-1].split(':')[0]
        next(self.records.glob('*baseline.txt')).write_text('edited')
        self.invoke('approve', self.change.name, '--for', decision, '--answer', 'yes', ok=False)

    def test_unowned_policy_requires_consent_before_running(self):
        self.project.parent.mkdir()
        self.project.write_text(json.dumps(PROJECT))
        message = self.invoke('init', 'signed', '--request', REQUEST, '--decide', 'auto')
        self.assertIn('APPROVAL', message)
        self.assertIn('APPROVAL', self.step())
        self.assertFalse(any(self.records.glob('*baseline*')))

    def test_changed_status_or_ledger_cannot_verify(self):
        self.start()
        path = self.change / 'status.md'
        original = path.read_bytes()
        path.write_bytes(original + b'VERIFIED')
        self.step(ok=False)
        path.write_bytes(original)
        ledger = self.records / 'goldfish-runs.tsv'
        ledger.write_bytes(ledger.read_bytes() + b'edit')
        self.step(ok=False)

    def test_optional_proof_missing_does_not_pass(self):
        self.start()
        self.step()
        self.design_path(dict(DESIGN, optional=['R1']))
        self.step()
        self.red()
        self.step()
        self.green()
        self.mode('unproven')
        self.assertIn('PARTIAL', self.step())
        self.invoke('verify', self.change.name, ok=False)

    def test_unreviewed_scope_is_refused(self):
        self.start()
        self.step()
        self.design()
        (self.repo / 'outside').write_text('unreviewed')
        self.assertIn('unexpected changed files', self.step(ok=False))
        self.assertFalse(any(self.records.glob('1-combined*')))

    def test_project_policy_changes_after_closure_require_owner(self):
        self.start()
        self.step()
        self.project.write_text(json.dumps(dict(PROJECT, rules=['changed'])))
        msg = self.invoke('init', 'another', '--request', 'Another')
        self.assertIn('APPROVAL', msg)
        self.assertIn('APPROVAL', self.invoke('run', '002-another'))

    def test_changed_baseline_copy_is_not_reused(self):
        self.start()
        self.step()
        next(self.records.glob('*baseline.txt')).write_text('edited')
        self.invoke('init', 'second', '--request', 'Next', '--decide', 'auto')
        self.assertNotIn('reused', self.invoke('run', '002-second'))

    def test_missing_id_and_negative_answer_never_authorize(self):
        self.start('mixed')
        request = self.step()
        decision = request.split('APPROVAL ')[-1].split(':')[0]
        for reply in ('no', 'not yet', 'maybe', 'decline please'):
            self.invoke('approve', self.change.name, '--for', decision, '--answer', reply, ok=False)
        (self.repo / 'lib.py').write_text('def total(x, y): return x - y\n')
        self.invoke('approve', self.change.name, '--for', decision, '--answer', 'yes', ok=False)

    def test_unapproved_existing_rules_do_not_run_a_changed_command(self):
        self.start()
        self.step()
        changed = json.loads(json.dumps(PROJECT))
        probe = self.path / 'ran'
        changed['commands']['version'] = f'touch "{probe}"'
        self.project.write_text(json.dumps(changed))
        message = self.invoke('init', 'pending', '--request', 'Next', '--decide', 'auto')
        self.assertIn('APPROVAL', message)
        self.invoke('run', '002-pending')
        self.assertFalse(probe.exists())
        self.project.write_text(json.dumps(PROJECT))
        decision = message.split('APPROVAL ')[-1].split(':')[0]
        self.invoke('approve', '002-pending', '--for', decision, '--answer', 'yes', ok=False)

    def test_session_recovers_from_failed_preflight(self):
        self.start()
        self.project.write_text(json.dumps(dict(PROJECT, sample=[['lib.py', 'does not exist', 'x']])))
        self.step(ok=False)
        self.project.write_text(json.dumps(PROJECT))
        self.assertIn('design.json', self.step())

    def test_uncovered_and_out_of_order_design_stops_before_review(self):
        self.start()
        self.step()
        data = json.loads(json.dumps(DESIGN))
        data['tasks'][0]['depends'] = ['T2']
        (self.records / 'design.json').write_text(json.dumps(data))
        self.step(ok=False)
        data['tasks'][0]['depends'] = []
        data['cases']['C1']['covers'] = ['R1']
        (self.records / 'design.json').write_text(json.dumps(data))
        self.step(ok=False)
        self.assertFalse(any(self.records.glob('1-combined*')))
