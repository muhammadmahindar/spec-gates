import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from grade import measure, review_record, timings
from jobs import JOBS, acceptance, checks, score_tests, seed, suite
from routing import classify, matches


class Oracles(unittest.TestCase):
    def test_expected_programs_pass_and_each_mutation_fails(self):
        for name, job in JOBS.items():
            code = job.start + job.reference
            self.assertTrue(all(acceptance(job, code).values()), name)
            for label, (old, new) in job.mutations.items():
                with self.subTest(task=name, mutant=label):
                    self.assertEqual(job.reference.count(old), 1)
                    self.assertFalse(all(acceptance(job, code.replace(old, new)).values()))

    def test_after_window_booking(self):
        job = JOBS['gaps']
        code = job.reference.replace(' or left >= end', '')
        self.assertFalse(all(acceptance(job, code).values()))

    def test_no_early_exit_credit(self):
        self.assertFalse(any(acceptance(JOBS['split'], 'raise SystemExit(0)').values()))

    def test_shutdown_output_and_class_level_skips_do_not_erase_results(self):
        job = JOBS['split']
        code = 'import atexit\natexit.register(print, "done")\n' + job.start + job.reference
        self.assertTrue(all(acceptance(job, code).values()))
        tests = '''import unittest
from library import split
class OtherPlatform(unittest.TestCase):
    @classmethod
    def setUpClass(cls): raise unittest.SkipTest('other platform')
    def test_optional(self): self.fail()
class T(unittest.TestCase):
    def test_split(self): self.assertEqual(split(-6, [3]), [-6])
'''
        self.assertEqual(score_tests(job, tests, code)['loses-sign'], 'killed')

    def test_skipped_case_and_private_helper_preserve_public_checks(self):
        job = JOBS['split']
        code = job.start + job.reference + '\ndef _helper(): return 2\n'
        tests = '''import unittest
from library import _helper, split
class T(unittest.TestCase):
    @unittest.skip('other platform')
    def test_unavailable(self): self.fail()
    def test_helper(self): self.assertEqual(_helper(), 2)
    def test_split(self): self.assertEqual(split(-6, [3]), [-6])
'''
        self.assertEqual(score_tests(job, tests, code)['loses-sign'], 'killed')

    def test_no_feature_no_credit(self):
        for job in JOBS.values():
            with tempfile.TemporaryDirectory() as tmp:
                repo = Path(tmp) / 'repo'
                seed(repo, job)
                report = checks(repo, job)
                self.assertFalse(any(report['private'].values()))
                self.assertEqual(report['suite'], 'passed')
                self.assertTrue(all(value == 'survived' for value in report['mutants'].values()))

    def test_bad_test_does_not_kill_all_mutants(self):
        job = JOBS['split']
        result = score_tests(job, 'import unittest\nclass T(unittest.TestCase):\n    def test_broken(self): self.fail()\n')
        self.assertEqual(set(result.values()), {'unscored'})

    def test_test_that_only_catches_one_fault(self):
        job = JOBS['split']
        result = score_tests(job, 'import unittest, library\nclass T(unittest.TestCase):\n    def test_negative(self): self.assertEqual(library.split(-6, [3]), [-6])\n')
        self.assertEqual([name for name, status in result.items() if status == 'killed'], ['loses-sign'])

    def test_stopped_builder_and_missing_observer_fields_leave_partial_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'usage/0').mkdir(parents=True)
            (folder / 'usage/0/usage.json').write_text(json.dumps({'usage': None, 'modelUsage': None, 'total_cost_usd': None}))
            (folder / 'usage/1').mkdir()
            (folder / 'usage/1/usage.json').write_text(json.dumps({'usage': {'output_tokens': 7}, 'total_cost_usd': 1.25}))
            for reply in (b'', b'{"result":"\xe2', b'null'):
                with self.subTest(reply=reply):
                    (folder / 'response.json').write_bytes(reply)
                    info = measure(folder)
                    self.assertFalse(info['complete'])
                    self.assertEqual((info['reviewer_launches'], info['models']), (2, []))
                    self.assertEqual((info['outputs'], info['list_usd']), (7, 1.25))

    def test_usage_is_not_zero_when_a_record_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'response.json').write_text(json.dumps({'num_turns': 1, 'total_cost_usd': 1.25, 'usage': {'output_tokens': 7}}))
            (path / 'usage/0').mkdir(parents=True)
            self.assertFalse(measure(path)['complete'])
            (path / 'usage/0/usage.json').write_bytes((path / 'response.json').read_bytes())
            info = measure(path)
            self.assertTrue(info['complete'])
            self.assertEqual(info['outputs'], 14)
            self.assertEqual(info['list_usd'], 2.5)


class Records(unittest.TestCase):
    def test_milestones_require_a_failing_replay_and_recorded_close(self):
        rows = [{'time': f'2026-01-01T00:00:0{i}Z', 'result': 'ok', 'report': name, 'snapshot': str(i)}
                for i, name in enumerate(('0-ready-report.md', '1-combined-r1-scope-report.md',
                                         '4a-T1-r1-test-first-report.md', '4a-T1-r2-test-first-report.md',
                                         '5-done-r1-done-table-report.md'))]
        replays = {'2': 'unrunnable', '3': 'failed'}
        info = timings(rows, replays, 1767225600, False)
        self.assertEqual(info['first_failing_red_s'], 3)
        self.assertEqual(info['last_planning_review_s'], 1)
        renewed = rows[:-1] + [{'time': '2026-01-01T00:00:05Z', 'result': 'ok',
                              'report': '3-tasks-g1-r1-coverage-report.md', 'snapshot': '5'}]
        self.assertEqual(timings(renewed, replays, 1767225600, False)['last_planning_review_s'], 1)
        self.assertIsNone(info['final_passing_review_s'])
        self.assertEqual(timings(rows, replays, 1767225600, True)['final_passing_review_s'], 4)
        rows[3]['result'] = 'interrupted'
        self.assertIsNone(timings(rows, replays, 1767225600, False)['first_failing_red_s'])

    def test_surviving_baseline_is_visible_only_in_original(self):
        for name, status in [('split', 'passed'), ('split-clean', 'failed')]:
            job = JOBS[name]
            self.assertEqual(suite(job.start.replace('sum(amounts)', 'sum(amounts[:-1])'), 'import unittest\n' + job.tests), status)

    def test_report_matches_the_latest_gate_not_a_passing_mention(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            folder = repo / 'specs/001-change'
            reviews = folder / 'reviews'
            reviews.mkdir(parents=True)
            report = reviews / '5-done-r1-done-table-report.md'
            report.write_text('NO FINDINGS\nEND OF REVIEW\n')
            digest = hashlib.sha256(report.read_bytes()).hexdigest()
            header = 'report\tresult\tsnapshot\treport_sha256\tledger_sha256_before\n'
            before = hashlib.sha256(header.encode()).hexdigest()
            snap = 'a' * 40
            row = f'{report.relative_to(repo)}\tok\t{snap}\t{digest}\t{before}\n'
            ledger = reviews / 'goldfish-runs.tsv'
            ledger.write_text(header + row)
            done = folder / 'done.md'
            done.write_text('Verdict: VERIFIED')
            recorded = hashlib.sha256(done.read_bytes()).hexdigest()
            report.with_name(report.name + '.log').write_text(f'== input: {done} (sha256 {recorded})\n')
            status = folder / 'status.md'
            for gate, result, approved, expected in [
                ('5-done', 'PASS', snap, True), ('5-done', 'NOT PASS', snap, False),
                ('5-done-g2', 'PASS', snap, False), ('5-done', 'PASS', 'b' * 40, False),
            ]:
                status.write_text(f'## Gates\n| {gate} | {snap} | {result} | 1 | {approved} | reviews/gate.md |\n')
                self.assertEqual(review_record(repo, JOBS['split'])['done_record_pass'], expected, result)
            status.write_text(f'## Gates\n| 5-done | {snap} | PASS | 1 | {snap} | reviews/gate.md |\n')
            done.write_text('Verdict: PARTIAL')
            self.assertFalse(review_record(repo, JOBS['split'])['done_record_pass'])

    def test_incomplete_and_changed_reviews_do_not_prove_closure(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(['git', 'init', '-q', repo], check=True)
            self.assertIsNone(review_record(repo, JOBS['split']))
            reviews = repo / 'specs/001-change/reviews'
            reviews.mkdir(parents=True)
            report = reviews / '0-ready-report.md'
            report.write_text('ready\nEND OF REVIEW\n')
            digest = hashlib.sha256(report.read_bytes()).hexdigest()
            header = 'report\tresult\tsnapshot\treport_sha256\tledger_sha256_before\n'
            before = hashlib.sha256(header.encode()).hexdigest()
            row = f'{report.relative_to(repo)}\tok\tunknown\t{digest}\t{before}\n'
            ledger = reviews / 'goldfish-runs.tsv'
            ledger.write_text(header + row)
            self.assertFalse(review_record(repo, JOBS['split'])['done_record_pass'])
            self.assertTrue(review_record(repo, JOBS['split'])['reports_match'])
            report.write_text('edited')
            self.assertFalse(review_record(repo, JOBS['split'])['reports_match'])
            ledger.write_text(header + row + row)
            self.assertFalse(review_record(repo, JOBS['split'])['chain_matches'])


class Routing(unittest.TestCase):
    def test_missing_registration_is_not_a_pass(self):
        with self.assertRaises(ValueError):
            classify([{'type': 'result', 'result': 'no'}])

    def test_a_mention_is_not_an_invocation(self):
        registered = {'type': 'system', 'subtype': 'init', 'skills': ['spec-gates'], 'tools': ['Skill']}
        self.assertEqual(classify([registered, {'type': 'result', 'result': 'Want spec-gates?'}])[0], 'mention')
        self.assertTrue(matches('skip', 'mention'))
        self.assertFalse(matches('run', 'mention'))
        self.assertTrue(matches('offer', 'mention'))
        self.assertFalse(matches('offer', 'run'))
        self.assertFalse(matches('offer', 'skip'))
        call = {'type': 'tool_use', 'name': 'Skill', 'input': {'skill': 'spec-gates'}}
        events = [registered, {'type': 'assistant', 'message': {'content': [call]}}, {'type': 'result', 'result': 'ROUTE_SELECTED'}]
        self.assertEqual(classify(events)[0], 'run')
