import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from jobs import PROJECTS


def outside_scope(repo, project):
    with TemporaryDirectory() as tmp:
        original = Path(tmp) / 'starter'
        project.seed(original)
        expected = {p.relative_to(original).as_posix(): p.read_bytes() for p in original.rglob('*') if p.is_file()}
    listed = subprocess.check_output(['git', 'ls-files', '-co', '-z', '--exclude-standard'], cwd=repo)
    paths = set(listed.decode().split('\0')) - {''}
    changes = []
    for name in sorted(paths | set(expected)):
        if name.startswith('specs/'):
            continue
        path = repo / name
        if path.is_symlink() or name in expected and not path.is_file():
            changes.append(name)
        elif name not in project.paths and (name not in expected or path.read_bytes() != expected[name]):
            changes.append(name)
    for pattern in getattr(project, 'forbidden_outputs', ()):
        changes.extend(path.relative_to(repo).as_posix() for path in repo.rglob(pattern))
    return sorted(set(changes))


def measure(folder):
    paths = [folder / 'response.json'] + [p / 'usage.json' for p in (folder / 'usage').iterdir() if p.is_dir()]
    records = []
    for path in paths:
        try:
            record = json.loads(path.read_text(encoding='utf-8'))
        except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(record, dict):
            records.append(record)
    usage = [r.get('usage') or {} for r in records]
    complete = len(records) == len(paths) and all(r.get('total_cost_usd') is not None and 'output_tokens' in (r.get('usage') or {}) for r in records)
    return {'reviewer_launches': len(paths) - 1, 'complete': complete,
            'models': sorted({m for r in records for m in (r.get('modelUsage') or {})}),
            'list_usd': round(sum(r.get('total_cost_usd') or 0 for r in records), 4),
            'inputs': sum(u.get('input_tokens', 0) for u in usage),
            'cache_read': sum(u.get('cache_read_input_tokens', 0) for u in usage),
            'cache_write': sum(u.get('cache_creation_input_tokens', 0) for u in usage),
            'outputs': sum(u.get('output_tokens', 0) for u in usage)}


def replay(repo, snapshot, project):
    if not re.fullmatch(r'[0-9a-f]{40,64}', snapshot):
        return 'missing'
    if subprocess.run(['git', 'cat-file', '-e', snapshot + '^{tree}'], cwd=repo, capture_output=True).returncode:
        return 'missing'
    files = {}
    for name in project.paths:
        data = subprocess.run(['git', 'cat-file', 'blob', f'{snapshot}:{name}'], cwd=repo, capture_output=True)
        if data.returncode:
            return 'unrunnable'
        files[name] = data.stdout.decode('utf-8')
    result = project.suite(files)
    return 'unrunnable' if result == 'invalid' else result


def timings(rows, replays, started, recorded):
    result = dict.fromkeys(('last_planning_review_s', 'first_failing_red_s', 'final_passing_review_s'))
    for row in rows:
        if row['result'] != 'ok' or not row.get('time') or started is None:
            continue
        end = datetime.fromisoformat(row['time'].replace('Z', '+00:00')).timestamp()
        seconds = max(0, round(end - started))
        name = Path(row['report']).name
        if result['first_failing_red_s'] is None and name.startswith(('1-combined-', '1-spec-', '2-plan-', '3-tasks-')):
            result['last_planning_review_s'] = seconds
        if (name.startswith('4a-') and replays.get(row['snapshot']) == 'failed'
                and result['first_failing_red_s'] is None):
            result['first_failing_red_s'] = seconds
        if recorded and name.startswith('5-done-'):
            result['final_passing_review_s'] = seconds
    return result


def final_review_complete(repo, rows, size, digest):
    last = rows[-1]
    match = re.match(r'^(5-done(?:-g\d+)?-r\d+)-', Path(last['report']).name)
    if not match:
        return False
    required = {'done-table', 'done-runs'}
    if size == 'L':
        required.update(('done-findings', 'done-tasks'))
    for row in rows:
        path = repo / row['report']
        prefix = match[1] + '-'
        if not path.name.startswith(prefix) or row['result'] != 'ok':
            continue
        role = re.sub(r'(?:-a2)?-report\.md$', '', path.name[len(prefix):])
        if role not in required:
            continue
        if row['snapshot'] != last['snapshot'] or row['base'] != last['base']:
            return False
        log = path.with_name(path.name + '.log')
        if not log.is_file() or not any(line.startswith('== input: ') and line.endswith(f'/done.md (sha256 {digest})')
                                        for line in log.read_text(encoding='utf-8').splitlines()):
            return False
        required.remove(role)
    return not required


def review_record(repo, project, started=None):
    ledgers = list(repo.glob('specs/*/reviews/goldfish-runs.tsv'))
    if len(ledgers) != 1:
        return None
    ledger = ledgers[0]
    folder = ledger.parent.parent
    status_file = folder / 'status.md'
    status = status_file.read_text(encoding='utf-8') if status_file.exists() else ''
    header, *lines = ledger.read_bytes().splitlines(keepends=True)
    fields = header.decode().rstrip('\n').split('\t')
    previous = hashlib.sha256(header)
    chain = reports = True
    rows = []
    for line in lines:
        values = line.decode().rstrip('\n').split('\t')
        if len(values) != len(fields):
            raise ValueError(f'Invalid ledger row in {ledger}')
        row = dict(zip(fields, values))
        chain &= row['ledger_sha256_before'] == previous.hexdigest()
        previous.update(line)
        path = repo / row['report']
        reports &= path.parent == ledger.parent and path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == row['report_sha256']
        rows.append(row)
    stages = {}
    test_runs = {}
    for row in rows:
        name = Path(row['report']).name
        stage = re.split(r'-r\d+-|-report\.md$', name, maxsplit=1)[0]
        stages[stage] = stages.get(stage, 0) + 1
        if name.startswith(('4a-', '4b-')) and row['result'] == 'ok':
            test_runs.setdefault(row['snapshot'], []).append(name)
    done = folder / 'done.md'
    recorded = False
    if done.is_file() and chain and reports and rows and rows[-1]['result'] == 'ok':
        row = rows[-1]
        path = repo / row['report']
        gate = re.match(r'^(5-done(?:-g\d+)?)-r\d+-', path.name)
        if gate:
            digest = hashlib.sha256(done.read_bytes()).hexdigest()
            log = path.with_name(path.name + '.log')
            proof = log.read_text(encoding='utf-8') if log.is_file() else ''
            table = status.partition('## Gates\n')[2].split('\n## ', 1)[0]
            entries = [[c.strip(' `*') for c in line.strip('|').split('|')] for line in table.splitlines() if line.startswith('|')]
            valid = any(len(e) == 6 and e[0] == gate[1] and e[2] == 'PASS' and e[4] == row['snapshot'] for e in entries)
            recorded = valid and any(line.startswith('== input: ') and line.endswith(f'/done.md (sha256 {digest})') for line in proof.splitlines())
            size = getattr(project, 'size', 'S')
            if recorded and size != 'S':
                recorded = f'Size: {size} ' in status and final_review_complete(repo, rows, size, digest)
    replays = {snap: replay(repo, snap, project) for snap in test_runs}
    return {'stages': stages, 'ledger_rows': len(rows), 'chain_matches': chain, 'reports_match': reports,
            'not_run': [row['result'] for row in rows if row['result'] != 'ok'],
            'replays': [{'reports': names, 'suite': replays[snap]} for snap, names in test_runs.items()],
            'timings': timings(rows, replays, started, recorded) if chain and reports else None,
            'done_record_pass': recorded}


def grade(folder):
    meta = json.loads((folder / 'trial.json').read_text(encoding='utf-8'))
    if meta.get('baseline_only'):
        raise ValueError('A baseline-only probe cannot be graded as a finished build')
    repo = folder / 'repo'
    project = PROJECTS[meta['task']]
    started = meta.get('started_at')
    if started is None and (folder / 'request.txt').exists():
        started = (folder / 'request.txt').stat().st_mtime
    if meta.get('setup_failed'):
        reviews, outside = None, None
        scores = {'suite': 'unscored', 'regression': 'unscored', 'private': {}, 'mutants': {}}
    else:
        reviews = review_record(repo, project, started)
        outside = outside_scope(repo, project)
        scores = project.checks(repo) if not outside else {'suite': 'out-of-scope', 'regression': 'unscored', 'private': {}, 'mutants': {}}
    usage = measure(folder)
    if meta['skill'] and (not reviews or usage['reviewer_launches'] != reviews['ledger_rows']):
        usage['complete'] = False
    return {'task': meta['task'], 'seed_tree': meta.get('seed_tree'), 'skill_sha256': meta.get('skill_sha256'),
            'profile': meta.get('profile'), 'limit': meta.get('limit'), 'idle_limit': meta.get('idle_limit'),
            'review_limit': meta.get('review_limit'), 'stop_reason': meta.get('stop_reason'), 'cleanup_error': meta.get('cleanup_error'),
            'seconds': meta['elapsed'], 'timeout': meta['timeout'],
            'builder_exit': meta['exit'], 'skill': meta['skill'], 'outside_scope': outside,
            'usage': usage, 'reviews': reviews, **scores}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folders', type=Path, nargs='+')
    args = parser.parse_args()
    print(json.dumps({folder.name: grade(folder) for folder in args.folders}, indent=2))
