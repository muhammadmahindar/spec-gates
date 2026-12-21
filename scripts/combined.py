import argparse
import csv
import hashlib
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event


HERE = Path(__file__).resolve().parent
FILES = ('spec.md', 'plan.md', 'tasks.md', 'test-plan.md')
LENSES = {
    'spec': 'spec-comprehension',
    'plan': 'plan-comprehension',
    'other': 'scope,clarity,assumptions,code-fit,rules,risk,design,coverage,order,test-plan,consistency',
}


def output(*cmd):
    return subprocess.check_output(cmd).decode('utf-8').rstrip('\n')


def tree(ref):
    return output('git', 'rev-parse', '--verify', '--end-of-options', ref + '^{tree}')


def roles(group, fix, auto):
    i = list(LENSES).index(group) + 1
    main = f'fix-recheck-{i}' if fix else LENSES[group].split(',')[0]
    if not auto or group == 'other':
        return [main]
    return [main, f'paraphrase-{i + 2 if fix else i}']


def previous(reviews, prefix, base, mode, fixes):
    gate = reviews / f'{prefix}-gate.md'
    if not gate.is_file():
        raise ValueError('finish the preceding round first')
    if f'Mode: {mode}' not in gate.read_text(encoding='utf-8').splitlines():
        raise ValueError('keep the same decision mode throughout the gate')
    auto = mode == 'auto'
    with (reviews / 'goldfish-runs.tsv').open(encoding='utf-8') as handle:
        rows = [r for r in csv.DictReader(handle, delimiter='\t')
                if Path(r['report']).name.startswith(prefix + '-') and r['result'] == 'ok']
    if not rows or {r['base'] for r in rows} != {base} or len({r['snapshot'] for r in rows}) != 1:
        raise ValueError('previous round missing or has inconsistent snapshots or base')
    snapshot = rows[0]['snapshot']
    reports = {Path(r['report']).name: r for r in rows}
    selected = {group: [] for group in fixes}
    for group in LENSES:
        for fix in (False, True):
            for i, role in enumerate(roles(group, fix, auto)):
                stem = f'{prefix}-{role}'
                found = [name for name in (stem + '-report.md', stem + '-a2-report.md') if name in reports]
                if not found and fix and i == 0:
                    break
                if len(found) != 1:
                    raise ValueError(f'expected one successful report for {stem}')
                path = reviews / found[0]
                if hashlib.sha256(path.read_bytes()).hexdigest() != reports[path.name]['report_sha256']:
                    raise ValueError(f'changed report: {path}')
                if group in selected:
                    selected[group].append(path)
    return snapshot, selected


def run(args):
    folder = args.folder
    root = Path(output('git', 'rev-parse', '--show-toplevel'))
    specs = Path(os.environ.get('SPEC_DIR', 'specs'))
    if root.resolve() != Path.cwd() or folder.parent != specs or folder.is_absolute() or '..' in folder.parts:
        raise ValueError('run at the repository root with a relative change folder directly under SPEC_DIR')
    reviews = folder / 'reviews'
    if not reviews.is_dir() or reviews.resolve() != root / reviews:
        raise ValueError('missing or symlinked reviews folder')
    base = tree(args.base)
    snapshot = output(HERE / 'snap.sh', 'take')
    artifacts = [folder / name for name in FILES]
    changes = set(output(HERE / 'snap.sh', 'names', base, snapshot).splitlines())
    if not changes.issubset({str(file) for file in artifacts}):
        raise ValueError('non-planning files changed since --base')
    for path in [*artifacts, specs / 'RULES.md']:
        entry = output('git', 'ls-tree', snapshot, '--', ':(literal)' + str(path))
        if not entry.startswith(('100644 blob ', '100755 blob ')):
            raise ValueError(f'missing or non-regular artifact: {path}')
    stem = f'1-combined-r{args.round}'
    if any(reviews.glob(stem + '-*-brief.md')) or (reviews / f'{stem}-gate.md').exists():
        raise ValueError('round already started; keep its records and finish missing calls individually')
    auto = args.decide == 'auto'
    fixes = args.fix
    if len(set(fixes)) != len(fixes) or (args.round == 1 and fixes):
        raise ValueError('name each group once, only on a fix round')
    old, originals = None, {}
    if args.round > 1:
        old, originals = previous(reviews, f'1-combined-r{args.round - 1}', base, args.decide, fixes)
        if bool(output(HERE / 'snap.sh', 'names', old, snapshot)) != bool(fixes):
            raise ValueError('changed artifacts require --fix; a confirmation round changes nothing')
    for group in fixes:
        role = roles(group, True, auto)[0]
        if not (reviews / f'{stem}-{role}-findings.md').read_text(encoding='utf-8').strip():
            raise ValueError(f'no findings for {group}')
    spec_bytes = subprocess.check_output(['git', 'cat-file', 'blob', f'{snapshot}:{artifacts[0]}'])
    for number, line in enumerate(spec_bytes.decode('utf-8').splitlines(), 1):
        if re.match(r'^\s*-\s+[*`]*R\d+\b', line):
            check = line.partition('Check:')[2].strip(' `*.')
            if re.fullmatch(r'R\d+-C\d+(?:[ ,;–-]+(?:R\d+-)?C?\d+)*', check):
                raise ValueError(f'{artifacts[0]}:{number}: give a concrete check or local scenario, not only test IDs')
    spec = reviews / f'{stem}-paraphrase-spec.md'
    if auto:
        with spec.open('xb') as dest:
            dest.write(spec_bytes)
    print(f'Round: {stem}\nSnapshot: {snapshot}\nBase: {base}', flush=True)

    stopped = Event()

    def launch(role, options, inputs=(), diff=None):
        prefix = f'{stem}-{role}'
        brief = reviews / f'{prefix}-brief.md'
        subprocess.run([sys.executable, HERE / 'brief.py', *options, brief], check=True)
        cmd = [HERE / 'goldfish.sh', '--no-setup', '--base', base]
        if diff:
            cmd.extend(['--diff', diff])
        attempts = []
        for suffix in ('', '-a2'):
            if stopped.is_set():
                raise RuntimeError('round stopped; check the failed reviewer')
            report = reviews / f'{prefix}{suffix}-report.md'
            attempts.append(report)
            result = subprocess.run([*cmd, brief, report, snapshot, *inputs])
            print(report.name, 'ran' if not result.returncode else 'did not run', flush=True)
            if not result.returncode:
                return attempts
            if result.returncode != 1 or not report.read_bytes().startswith(b'REVIEW DID NOT RUN'):
                break
            if report.read_bytes().startswith(b'REVIEW DID NOT RUN: native session stopped'):
                raise RuntimeError('native session stopped; no fallback')
            if report.read_bytes().startswith(b'REVIEW DID NOT RUN: Claude subscription required'):
                raise RuntimeError('Claude subscription required; stop and check the sign-in')
        raise RuntimeError(f'stop: {role} did not run; inspect {report}')

    def review(group, fix):
        names = roles(group, fix, auto)
        options = ['--snapshot', snapshot, '--lens', 'fix-recheck' if fix else LENSES[group]]
        if group == 'spec':
            options.extend(['--review', artifacts[0]])
        elif group == 'plan':
            options.extend(['--review', artifacts[1], '--also', artifacts[0]])
        else:
            for path in artifacts:
                options.extend(['--review', path, '--template', 'SIZE=S ' + path.name])
        inputs = []
        if fix:
            options.extend(['--original-lens', LENSES[group], '--fix-diff', old,
                            '--findings', reviews / f'{stem}-{names[0]}-findings.md'])
            inputs = originals[group]
            for path in inputs:
                options.extend(['--original-report', path])
        attempts = launch(names[0], options, inputs, old if fix else None)
        if len(names) == 1:
            return attempts
        report = attempts[-1]
        return attempts + launch(names[1], ['--paraphrase', group, '--report', report, '--spec', spec], [report, spec])

    def worker(group, fix):
        if stopped.is_set():
            return []
        try:
            return review(group, fix)
        except Exception:
            stopped.set()
            raise

    work = [('other', False), ('spec', False), ('plan', False)] + [(g, True) for g in fixes]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(worker, *item) for item in work]
        reports = [path for future in futures for path in future.result()]
    if output(HERE / 'snap.sh', 'names', snapshot):
        raise ValueError('the working tree changed during review; do not close this round')
    gate = reviews / f'{stem}-gate.md'
    with gate.open('x', encoding='utf-8') as file:
        file.write(f'# {stem}\n\nSnapshot: {snapshot}\nBase: {base}\nMode: {args.decide}\n\n## Reports\n')
        for path in reports:
            file.write(f'- [{path.name}]({path.name})\n')
    print(f'Complete the report at {gate}. Reviewers ran; no verdict has been recorded.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run one SIZE=S combined round. Never decides or closes a gate.')
    parser.add_argument('folder', type=Path)
    parser.add_argument('--base', required=True)
    parser.add_argument('--round', required=True, type=int)
    parser.add_argument('--decide', choices=('auto', 'mixed', 'user'), required=True)
    parser.add_argument('--jobs', type=int, required=True)
    parser.add_argument('--fix', action='append', choices=LENSES, default=[])
    options = parser.parse_args()
    if options.round < 1 or options.jobs < 1:
        parser.error('round and jobs must be positive')
    try:
        run(options)
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f'combined: {error}')
