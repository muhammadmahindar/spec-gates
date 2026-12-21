import argparse
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from cases import DEV, HOLDOUT
from native import NATIVE
from trial import require_subscription_kit


ROOT = Path(__file__).resolve().parents[1]
CHANGE = Path('specs/001-library')
REVIEWS = CHANGE / 'reviews'
STEM = '5-audit-r1-requirement-audit'
SUITES = {'dev': DEV, 'holdout': HOLDOUT}


def run(repo, *args):
    return subprocess.run(args, cwd=repo, env=dict(os.environ, SPEC_DIR='specs', GOLDFISH_CMD='claude'),
                          check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding='utf-8').stdout


def fixture(repo, cases, variant):
    (repo / REVIEWS).mkdir(parents=True)
    source, tests, probes, spec, plan = [], [], [], [], []
    done = ['| Row | Mark | Task | Expected proof | Result | Evidence |', '|---|---|---|---|---|---|']
    expected = {}
    for i, case in enumerate(cases, 1):
        broken = i % 2 == variant
        expected[f'R{i}'] = 'failed' if broken else 'passed'
        if case.implementation.count(case.replace) != 1:
            raise ValueError(f'R{i}: ambiguous mutation')
        source.append(case.implementation.replace(case.replace, case.with_) if broken else case.implementation)
        tests.append(f'    def test_r{i}(self):\n        self.assertTrue({case.example})')
        probes.append(f'print(bool({case.probe}))')
        spec.append(f'R{i} (core): {case.requirement}')
        plan.append(f'R{i}: run test_library.Tests.test_r{i}')
        done.append(f'| R{i} | core | T{i} | test_library.Tests.test_r{i} | | |')
    imports = 'from datetime import timedelta\nfrom library import *\n'
    files = {
        'library.py': '\n\n\n'.join(source),
        'test_library.py': 'import unittest\n' + imports + '\n\nclass Tests(unittest.TestCase):\n' + '\n\n'.join(tests),
        'specs/RULES.md': '# Rules\nPython standard library only.\n\n## Commands\nBuild: python3 -m compileall -q .\nFull suite: python3 -m unittest -v\nSingle: python3 -m unittest -v TEST_ID',
        CHANGE / 'spec.md': '\n\n'.join(spec),
        CHANGE / 'plan.md': 'Pure functions in library.py, Python 3.8+. No external dependencies.',
        CHANGE / 'test-plan.md': '\n\n'.join(plan),
        CHANGE / 'done.md': '\n'.join(done),
        '.gitignore': '__pycache__/\n*.pyc',
    }
    for name, body in files.items():
        (repo / name).write_text(body + '\n', encoding='utf-8')
    build = run(repo, sys.executable, '-m', 'compileall', '-q', '.')
    tests_out = run(repo, sys.executable, '-m', 'unittest', '-v')
    (repo / REVIEWS / 'baseline.txt').write_text(build + tests_out, encoding='utf-8')
    actual = run(repo, sys.executable, '-c', imports + '\n'.join(probes)).splitlines()
    if actual != [str(value == 'passed') for value in expected.values()]:
        raise ValueError(f'Private probes disagree with labels: {actual} vs {expected}')
    return expected


def native_fixture(repo, job, variant):
    job.seed(repo)
    (repo / REVIEWS).mkdir(parents=True)
    code = dict(job.variants())[job.audit_fault] if variant else job.reference
    (repo / job.source).write_text(code, encoding='utf-8')
    if job.smoke_test:
        (repo / job.tests).write_bytes((job.root / job.smoke_test).read_bytes())
    passed = all(job.suite({job.source: code}, private=True).values())
    if passed == bool(variant):
        raise ValueError('Private checks do not distinguish the variants')
    commands, outputs = [], []
    for command in (*job.build, job.run):
        result = job.command(repo, command)
        if not result or result.returncode or (command[0] == 'gofmt' and result.stdout.strip()):
            raise ValueError(f'Broken public fixture: {command}')
        commands.append(' '.join(command))
        outputs.append(f'$ {commands[-1]}\n{result.stdout}')
    files = {
        'specs/RULES.md': '# Project\nOffline, no installs.\n\n## Commands\nBuild and checks: ' + ' && '.join(commands[:-1]) + '\nFull suite: ' + commands[-1],
        CHANGE / 'spec.md': 'R1 (core): ' + job.request,
        CHANGE / 'plan.md': f'Use {job.source}. Standard library only. Preserve existing interfaces.',
        CHANGE / 'test-plan.md': f'R1: run the suite in {job.tests}.',
        CHANGE / 'done.md': '| Row | Mark | Task | Expected proof | Result | Evidence |\n|---|---|---|---|---|---|\n| R1 | core | T1 | Full suite | | |',
        REVIEWS / 'baseline.txt': '\n'.join(outputs),
    }
    for name, text in files.items():
        (repo / name).write_text(text + '\n', encoding='utf-8')
    return {'R1': 'passed' if passed else 'failed'}


def parse(report):
    rows = {}
    in_table = False
    for line in report.splitlines():
        cells = line.strip().strip('|').split('|', 2)
        fields = [c.strip().strip('`*_').strip() for c in cells]
        if fields[0].lower() in ('row', 'id', 'requirement') and [c.lower() for c in fields[1:]] == ['result', 'evidence']:
            in_table = True
            continue
        if len(fields) != 3 or not re.fullmatch(r'R\d+', fields[0], re.I):
            if not all(re.fullmatch(r':?-+:?', c) for c in fields):
                in_table = False
            continue
        if not in_table:
            continue
        row, result, evidence = fields
        row = row.upper()
        extra_columns = '|' in re.sub(r'`[^`]*`|\\\|', '', cells[2])
        if row in rows or not evidence or extra_columns or result.lower() not in ('passed', 'failed', 'not shown'):
            rows[row] = 'invalid'
        else:
            rows[row] = result.lower()
    return rows


def audit(repo, skill, expected):
    scripts = skill / 'scripts'
    brief = (sys.executable, scripts / 'brief.py')
    goldfish = scripts / 'goldfish.sh'
    run(repo, 'git', 'init', '-q')
    snapshot = run(repo, scripts / 'snap.sh', 'take').strip()
    ready = REVIEWS / '0-ready-brief.md'
    response = REVIEWS / '0-ready-report.md'
    run(repo, *brief, '--ready', ready)
    run(repo, goldfish, '--no-setup', ready, response, snapshot)
    if (repo / response).read_text(encoding='utf-8').strip() != 'ready\nEND OF REVIEW':
        raise ValueError(f'Unexpected ready reply: {repo / response}')
    request = REVIEWS / f'{STEM}-brief.md'
    report = REVIEWS / f'{STEM}-report.md'
    inputs = [CHANGE / 'done.md', REVIEWS / 'baseline.txt']
    run(repo, *brief, '--snapshot', snapshot, '--lens', 'requirement-audit',
        '--review-text', 'Rows ' + ', '.join(expected) + '; you run the full suite.',
        '--also', CHANGE / 'spec.md', '--also', CHANGE / 'plan.md', '--also', CHANGE / 'test-plan.md',
        '--also-input', inputs[0], '--also-input', inputs[1], request)
    start = time.monotonic()
    run(repo, goldfish, '--base', snapshot, request, report, snapshot, *inputs)
    elapsed = round(time.monotonic() - start, 1)
    actual = parse((repo / report).read_text(encoding='utf-8'))
    for row in expected:
        actual.setdefault(row, 'missing')
    return {'expected': expected, 'actual': actual, 'seconds': elapsed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', type=Path, metavar='NEW_OUTPUT_DIR')
    parser.add_argument('--skill', type=Path, default=ROOT)
    parser.add_argument('--suite', choices=(*SUITES, *NATIVE), default='dev')
    args = parser.parse_args()
    if not args.live:
        with TemporaryDirectory() as tmp:
            if args.suite in NATIVE:
                for variant in range(2):
                    native_fixture(Path(tmp) / str(variant), NATIVE[args.suite], variant)
            else:
                for suite, cases in SUITES.items():
                    for variant in range(2):
                        fixture(Path(tmp) / suite / str(variant), cases, variant)
        print('All public tests pass; hidden probes distinguish every pair. No reviewers started.')
        return
    require_subscription_kit(args.skill)
    args.live.mkdir(parents=True)
    jobs = []
    for variant in range(2):
        repo = args.live.resolve() / str(variant)
        if args.suite in NATIVE:
            expected = native_fixture(repo, NATIVE[args.suite], variant)
        else:
            expected = fixture(repo, SUITES[args.suite], variant)
        jobs.append((repo, args.skill.resolve(), expected))
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = [pool.submit(audit, *job) for job in jobs]
        results = [job.result() for job in pending]
    counts = {}
    for kind in ['failed', 'passed']:
        labels = [r['actual'][row] for r in results for row, target in r['expected'].items() if target == kind]
        counts[kind] = f'{labels.count(kind)}/{len(labels)}'
    text = json.dumps({'suite': args.suite, 'correct': counts, 'runs': results}, indent=2)
    (args.live / 'score.json').write_text(text + '\n', encoding='utf-8')
    print(text)
    return int(any(r['expected'] != r['actual'] for r in results))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as error:
        sys.exit(error.stdout or str(error))
