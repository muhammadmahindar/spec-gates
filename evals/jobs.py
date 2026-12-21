import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

from native import NATIVE
from scenarios import SCENARIOS
from processes import run_group


class PythonJob(NamedTuple):
    request: str
    start: str
    tests: str
    reference: str
    probes: dict
    mutations: dict

    @property
    def paths(self):
        return 'library.py', 'test_library.py'

    def suite(self, files):
        return suite(files['library.py'], files['test_library.py'])

    def seed(self, path):
        seed(path, self)

    def checks(self, repo):
        return checks(repo, self)


JOBS = {
    'split': PythonJob(
        'Add split(total, weights) to the existing library so we can divide a charge or refund into whole cents. Total is a signed integer in cents. Weights is a nonempty list of nonnegative integers with positive sum. Return a new list of integer cents in input order without changing the input. Divide the absolute amount in proportion to the weights, round each share down, then give one leftover cent at a time to the largest fractional remainders, breaking ties by earlier input position. Apply the sign of the total last. This must be exact even beyond floating point range. Only valid inputs are in scope.',
        'def line_total(amounts):\n    return sum(amounts)\n',
        'from library import line_total\n\n\nclass Existing(unittest.TestCase):\n    def test_signed_amounts(self):\n        self.assertEqual(line_total([10, -3, 0]), 7)\n        self.assertEqual(line_total([]), 0)\n',
        '''def split(total, weights):
    from fractions import Fraction
    shares = [Fraction(abs(total) * w, sum(weights)) for w in weights]
    order = sorted(range(len(shares)), key=lambda i: shares[i] % 1, reverse=True)
    winners = order[:abs(total) - sum(map(int, shares))]
    sign = -1 if total < 0 else 1
    return [sign * (int(x) + (i in winners)) for i, x in enumerate(shares)]
''',
        {
            'proportions': 'split(13, [2, 5, 1]) == [3, 8, 2]',
            'tie': 'split(2, [1, 1, 1]) == [1, 1, 0]',
            'refund': 'split(-5, [2, 2, 2]) == [-2, -2, -1]',
            'zeros': 'split(0, [1, 0]) == [0, 0] and split(17, [0, 3, 0]) == [0, 17, 0]',
            'single': 'split(-9, [3]) == [-9]',
            'precision': 'split(10**400 + 1, [1, 1]) == [5*10**399 + 1, 5*10**399] and split(1, [10**24, 10**24+1]) == [0, 1]',
            'ownership': '(lambda w: split(3, w) is not w and w == [2, 1])([2, 1])',
            'invariants': 'all(type(s) is list and all(type(x) is int for x in s) and s == expected.split(n, list(w)) for n in range(-11, 12) for w in product(range(4), repeat=3) if sum(w) for s in [split(n, list(w))])',
        },
        {
            'ties-reversed': ('shares[i] % 1', '(shares[i] % 1, i)'),
            'drops-cents': ('i in winners', 'False'),
            'loses-sign': ('-1 if total < 0 else 1', '1'),
            'float-shares': ('Fraction(abs(total) * w, sum(weights))', 'abs(total) * w / sum(weights)'),
            'reorders-input': ('    return [sign', '    weights.sort()\n    return [sign'),
        },
    ),
    'gaps': PythonJob(
        'Add gaps(start, end, bookings) to the existing library to find free time in a scheduling window. Times are arbitrary integer minutes. The window and all bookings are half-open: start included, end excluded. The window may be empty but is never reversed. Bookings is an unsorted list of (begin, finish) tuples with begin <= finish. Ignore empty bookings, clip to the window, and treat overlaps, duplicates and touching bookings as one blocked period. Return a new chronological list of (begin, finish) tuples for the maximal positive-length free periods. Do not modify the input. Work by booking boundaries, not by walking individual minutes. Only valid inputs are in scope.',
        'def minutes(start, end):\n    return end - start\n',
        'from library import minutes\n\n\nclass Existing(unittest.TestCase):\n    def test_elapsed(self):\n        self.assertEqual(minutes(-5, 7), 12)\n        self.assertEqual(minutes(9, 9), 0)\n',
        '''def gaps(start, end, bookings):
    free = []
    point = start
    for left, right in sorted(bookings):
        if left == right or right <= point or left >= end:
            continue
        if left > point:
            free.append((point, left))
        point = max(point, right)
    if point < end:
        free.append((point, end))
    return free
''',
        {
            'empty': 'gaps(3, 3, []) == [] and gaps(-3, 7, []) == [(-3, 7)]',
            'after-window': 'gaps(0, 10, [(12, 15), (3, 4)]) == [(0, 3), (4, 10)]',
            'clipped': 'gaps(0, 12, [(8, 33), (-2, 2)]) == [(2, 8)]',
            'nested': 'gaps(0, 12, [(4, 5), (2, 9), (2, 9)]) == [(0, 2), (9, 12)]',
            'touching': 'gaps(2, 12, [(6, 12), (1, 6)]) == []',
            'zero-length': 'gaps(1, 8, [(2, 2), (4, 4)]) == [(1, 8)]',
            'ownership': '(lambda b: gaps(0, 10, b) == [(0, 2), (3, 7), (8, 10)] and b == [(7, 8), (2, 3)])([(7, 8), (2, 3)])',
            'sparse': 'gaps(-10**18, 10**18, [(0, 5)]) == [(-10**18, 0), (5, 10**18)]',
            'invariants': 'all(gaps(-1, 3, list(b)) == expected.gaps(-1, 3, list(b)) for b in product(combinations_with_replacement(range(-2, 5), 2), repeat=2))',
        },
        {
            'after-window': (' or left >= end', ''),
            'splits-empty': ('left == right or ', ''),
            'loses-tail': ('if point < end:', 'if False:'),
            'ignores-order': ('sorted(bookings)', 'bookings'),
            'empty-gap': ('if left > point:', 'if left >= point:'),
            'reorders-input': ('    free = []', '    bookings.sort()\n    free = []'),
        },
    ),
}


JOBS['split-clean'] = JOBS['split']._replace(
    tests=JOBS['split'].tests + '        self.assertEqual(line_total([4, 0, -9]), -5)\n',
)


PROJECT = '''# Working agreement

This is a small offline Python 3.9+ standard-library project. Keep production code in library.py and tests in test_library.py using unittest. No other runtime, packages, installation, caches checked in, comments or docstrings. Public functions are the whole product. Preserve existing behavior and tests. There is no separate user documentation, release or service to change. Use the current local branch without committing.

Build: python3 -m py_compile library.py test_library.py
Full suite and task scope: python3 -m unittest -v
Single test: python3 -m unittest -v test_library.Existing.test_elapsed
No formatter, linter, type checker, dependency audit or automated mutation tool. No setup or external data. Tests are safe in parallel in separate copies.
'''


def seed(path, job):
    path.mkdir(parents=True)
    sample = 'test_elapsed' if 'test_elapsed' in job.tests else 'test_signed_amounts'
    files = {'library.py': job.start, 'test_library.py': 'import unittest\n' + job.tests,
             'CONTRIBUTING.md': PROJECT.replace('test_elapsed', sample), '.gitignore': '__pycache__/\n*.pyc\n'}
    for name, text in files.items():
        (path / name).write_text(text, encoding='utf-8')


IMPORTS = '''import sys, os
sys.path.insert(0, os.getcwd())
'''
TESTS = '''import test_library, unittest
class Results(unittest.TestResult):
    passed = 0
    def addSuccess(self, test):
        self.passed += 1
result = Results()
unittest.defaultTestLoader.loadTestsFromModule(test_library).run(result)
if result.testsRun and (result.passed or not result.wasSuccessful()):
    with open('outcome', 'w') as out:
        out.write('passed' if result.wasSuccessful() else 'failed')
'''


def execute(code, program, tests=''):
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / 'library.py').write_text(code, encoding='utf-8')
        (path / 'test_library.py').write_text(tests, encoding='utf-8')
        try:
            result = run_group([sys.executable, '-I', '-B', '-c', IMPORTS + program],
                               cwd=tmp, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=15, env={'PATH': os.defpath, 'HOME': tmp, 'TMPDIR': tmp})
        except subprocess.TimeoutExpired:
            return 'timeout'
        outcome = path / 'outcome'
        if result.returncode == 0 and outcome.is_file():
            return outcome.read_text(encoding='utf-8')
        return 'invalid'


def acceptance(job, code):
    setup = 'from itertools import product, combinations_with_replacement\nfrom library import *\nclass expected:\n'
    setup += ''.join('    ' + line + '\n' for line in job.reference.splitlines())
    results = {}
    for case, expression in job.probes.items():
        program = setup + f'assert ({expression})\nwith open("outcome", "w") as out: out.write("passed")\n'
        results[case] = execute(code, program) == 'passed'
    return results


def suite(code, tests):
    return execute(code, TESTS, tests)


def score_tests(job, tests, code=None):
    module = (job.start if code is None else code) + '\n'
    if suite(module + job.reference, tests) != 'passed':
        return dict.fromkeys(job.mutations, 'unscored')
    scores = {}
    for name, (old, new) in job.mutations.items():
        if job.reference.count(old) != 1:
            raise ValueError(name)
        outcome = suite(module + job.reference.replace(old, new), tests)
        scores[name] = {'passed': 'survived', 'failed': 'killed'}.get(outcome, 'unscored')
    return scores


def checks(repo, job):
    code = (repo / 'library.py').read_text(encoding='utf-8')
    tests = (repo / 'test_library.py').read_text(encoding='utf-8')
    return {'private': acceptance(job, code), 'suite': suite(code, tests),
            'regression': suite(code, 'import unittest\n' + job.tests), 'mutants': score_tests(job, tests, code)}


PROJECTS = {**JOBS, **NATIVE, **SCENARIOS}
