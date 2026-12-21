import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import suppress
from pathlib import Path


HERE = Path(__file__).resolve().parent
ARTIFACTS = ('spec.md', 'plan.md', 'tasks.md', 'test-plan.md')
COMMANDS = ('version', 'build', 'format', 'lint', 'typecheck', 'test', 'audit')


def require(value, message):
    if not value:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def digest(value):
    return hashlib.sha256(value).hexdigest()


def read(path):
    return Path(path).read_text(encoding='utf-8')


def write(path, value):
    path = Path(path)
    require(not path.is_symlink(), f'symlink: {path}')
    data = value.encode('utf-8') if isinstance(value, str) else value
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)


def call(*args, data=None):
    return subprocess.check_output(args, input=data).decode('utf-8').rstrip('\n')


def snap(*args):
    return call(HERE / 'snap.sh', *args)


def changed(start, end):
    return set(snap('names', start, end).splitlines())


def content(tree, path):
    return subprocess.check_output(['git', 'cat-file', 'blob', f'{tree}:{path}'])


def relative(name):
    require(isinstance(name, str) and name and not name.startswith(('-', '/')) and
            '..' not in Path(name).parts and str(Path(name)) == name and name != '.' and
            not re.search(r'[\r\n\t]', name), f'expected relative path: {name}')
    return name


def text(value):
    require(isinstance(value, str) and value.strip() and not re.search(r'\[NEEDS CLARIFICATION|<\.\.\.>', value), 'empty or unresolved text')
    return value.strip()


def strings(seq, name):
    require(isinstance(seq, list) and all(isinstance(x, str) and x.strip() for x in seq), f'expected list of strings: {name}')
    require(len(seq) == len(set(seq)), f'duplicate item: {name}')
    return seq


def project_files(project, specs):
    require(set(project) <= {'commands', 'rules', 'sources', 'sample', 'mutation', 'setup', 'timeout', 'parallel', 'proofs'}, 'unknown project field')
    proofs = project.get('proofs', {})
    require(isinstance(proofs, dict), 'proofs must map names to local commands')
    for name, cmd in proofs.items():
        require(re.fullmatch(r'[a-z][a-z0-9-]*', name) and '\n' not in text(cmd) and '\r' not in cmd,
                'use lower-case proof names and one local command each')
    commands = project['commands']
    require(isinstance(commands, dict) and not set(commands) - set(COMMANDS), 'unsupported command')
    require('version' not in commands or commands['version'] != 'none', 'omit missing version commands')
    for cmd in (*commands.values(), project.get('setup', 'none'), project.get('mutation', 'manual')):
        require('\n' not in text(cmd) and '\r' not in cmd, 'one command per entry')
    require(commands.get('test') not in (None, 'none'), 'an executable full test command is required')
    require(type(project.get('timeout', 3600)) is int and project.get('timeout', 3600) >= 3600, 'timeout must be at least 3600')
    require(type(project.get('parallel', False)) is bool, 'parallel must be boolean')
    sources = strings(project['sources'], 'sources')
    for source in sources:
        require(Path(relative(source)).is_file(), f'missing project rule {source}')
    for name in ('AGENTS.md', 'CLAUDE.md', 'CONTRIBUTING.md', 'CONTRIBUTING'):
        require(not Path(name).is_file() or name in sources, f'include {name} in sources')
    rules = strings(project['rules'], 'rules')
    require(rules, 'list project rules')
    body = ['# Project rules', '## Source of truth', *sources, '## Rules', *[f'- {r}' for r in rules],
            '## Commands', *[f'- {k}: {commands.get(k, "none")}' for k in COMMANDS],
            *[f'- Release proof {key}: {value}' for key, value in proofs.items()],
            '- Task and single-case checks: run the full suite in a clean copy.',
            '- Parallel in separate copies: ' + ('yes' if project.get('parallel') else 'no'),
            '- Mutation: ' + project.get('mutation', 'manual'),
            'For manual mutation cover every changed production branch, condition, computation, state change and return value. Try a plausible wrong behavior per target. Use the baseline sample on existing code. Apply one exact replacement per fresh export. Record the test output and exit; build or setup failures and empty runs are not kills. Check the clean control after the mutations.',
            '## Baseline', 'Each change records its own baseline evidence, provenance and owner decisions in its reviews and status.']
    conf = f'SETUP={project.get("setup", "")}\nENV=\nMODEL=\nTIMEOUT={project.get("timeout", 3600)}\n'
    return {specs / 'RULES.md': '\n'.join(body) + '\n', specs / 'goldfish.conf': conf}


def design_files(design, request, folder, proofs=()):
    stories, tasks = design['stories'], design['tasks']
    requirements, success, cases = design['requirements'], design['success'], design['cases']
    require(stories and tasks and requirements and success and cases, 'empty design')
    require(set(design) <= {'goal', 'limits', 'assumptions', 'stories', 'requirements', 'success', 'context', 'design', 'alternative',
                            'quickstart', 'lifecycle', 'risks', 'cases', 'tasks', 'optional', 'unverified', 'after_release', 'decisions'}, 'unknown design field')
    spec = ['# ' + folder.name, 'Request: ' + request, 'Goal: ' + text(design['goal']), 'Out of scope: ' + text(design['limits']), '## Stories']
    rows = {}
    for i, story in enumerate(stories, 1):
        require(story['id'] == f'S{i}' and story['scenarios'], 'expected stories S1, S2, ... with scenarios in priority order')
        spec.append(f'### Story {i} (P{i}): ' + text(story['goal']))
        for k, v in story['scenarios'].items():
            require(re.fullmatch(fr'S{i}\.\d+', k), f'bad scenario ID {k}')
            rows[k] = text(v)
    for group, pattern in [(requirements, r'R\d+'), (success, r'SC\d+')]:
        for k, v in group.items():
            require(re.fullmatch(pattern, k), f'bad row ID {k}')
            rows[k] = text(v)
    optional = set(strings(design.get('optional', []), 'optional'))
    require(optional <= rows.keys(), 'unknown optional ID')
    marks = {k: 'optional' if k in optional else 'core' for k in rows}
    spec += ['## Local checks', *[f'- {k} ({marks[k]}): {v}' for k, v in rows.items()], '## Assumptions',
             *strings(design['assumptions'], 'assumptions'), *['UNVERIFIED: ' + v for v in strings(design.get('unverified', []), 'unverified')],
             '## After release', *strings(design.get('after_release', []), 'after_release'), '## Clarifications', *strings(design.get('decisions', []), 'decisions')]
    plan = ['# Plan']
    for key in ('context', 'design', 'alternative', 'quickstart', 'lifecycle'):
        plan += ['## ' + key.title(), text(design[key])]
    plan += ['## Rules check', 'All project rules apply. No exceptions.']
    checks = ['# Test plan', '## Risk sweep', text(design['risks']), '## Cases']
    for key, case in cases.items():
        require(set(case) <= {'covers', 'check', 'proofs'}, f'{key}: expected covers, check and optional proofs')
        covers = strings(case['covers'], 'covers')
        require(re.fullmatch('C[0-9]+', key) and covers and set(covers) <= rows.keys(), f'bad case or coverage: {key}')
        checks.append(f'- {key} ({", ".join(covers)}): ' + text(case['check']))
        if 'proofs' in case:
            needed = strings(case['proofs'], f'{key} proofs')
            require(set(needed) <= set(proofs), f'{key}: unknown proofs: {sorted(set(needed) - set(proofs))}')
            checks.append('  Required proofs: ' + (', '.join(needed) or 'full suite only'))
    checks += ['## Existing tests', 'Preserve all existing checks. No weakening or deletion.']
    mapping = {k: [] for k in rows}
    schedule = ['# Tasks']
    owners = {}
    done, assigned_proofs = set(), set()
    for i, task in enumerate(tasks, 1):
        key = f'T{i}'
        require(task['id'] == key and set(strings(task['depends'], 'depends')) <= done, f'invalid dependency order for {key}')
        ids = strings(task['cases'], 'cases')
        require(ids and set(ids) <= cases.keys(), f'unknown cases for {key}')
        files = strings(task['files'], 'files')
        tests = strings(task['tests'], 'tests')
        require(files and tests and not set(files).intersection(tests), 'name distinct production and test paths')
        for path in files + tests:
            require(folder.parent not in Path(relative(path)).parents, 'task cannot change the records')
        targets = strings(task.get('proofs', []), f'{key} proofs')
        available = set(targets)
        require(available <= set(proofs), f'{key}: unknown proof command')
        require(not proofs or targets, f'{key}: name at least one relevant proof')
        for case in ids:
            missing = set(cases[case].get('proofs', [])) - available
            require(not missing, f'{case}: {key} cannot supply required proofs: {sorted(missing)}')
            owners.setdefault(case, {})[key] = available
            for row in cases[case]['covers']:
                mapping[row].append(f'{key}/{case}')
        done.add(key)
        assigned_proofs.update(available)
        schedule += [f'- **{key}**: ' + text(task['goal']), '  Tests first: ' + ', '.join(ids) + ' in ' + ', '.join(tests),
                     '  Additional proof: ' + (', '.join(targets) or 'none'),
                     '  Production: ' + ', '.join(files), '  Depends on: ' + (', '.join(task['depends']) or 'none'),
                     '  Done when: listed tests and acceptance cases pass, no new failures, every changed-line mutant killed or independently claimed.']
    require(assigned_proofs == set(proofs), f'unassigned proofs: {sorted(set(proofs) - assigned_proofs)}')
    for case, assignments in owners.items():
        if proofs and len(assignments) > 1 and 'proofs' not in cases[case]:
            require(set.intersection(*assignments.values()),
                    f'{case}: {", ".join(assignments)} have no common proof; split the case, assign it where '
                    'all its proofs run, or declare case proofs: [] if the full suite alone proves it')
    missing = [key for key in rows if not mapping[key]]
    unused = sorted(cases.keys() - owners.keys())
    require(not missing and not unused, f'incomplete coverage: {missing}; unassigned cases {unused}')
    documents = {folder / name: '\n'.join(lines) + '\n' for name, lines in zip(ARTIFACTS, [spec, plan, schedule, checks])}
    return documents, {k: [marks[k], ', '.join(v)] for k, v in mapping.items()}


def execute(cmd, cwd, timeout, stdin=b'', setup=False):
    env = {key: value for key, value in os.environ.items() if key in ('HOME', 'USER', 'PATH', 'LANG', 'SHELL', 'TMPDIR', 'TZ') or key.startswith('LC_')}
    if setup:
        env['GOLDFISH_MAIN'] = str(Path.cwd())
    args = ['bash', '-eo', 'pipefail', '-c', cmd]
    cancel = os.environ.get('SPEC_GATES_CANCEL_FILE')
    if cancel:
        require(not Path(cancel).exists(), 'project check cancelled')
        args = [sys.executable, '-I', '-B', HERE / 'engine_files.py', str(os.getpid()), cancel, *args]
    with subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True) as p:
        try:
            out, _ = p.communicate(input=stdin, timeout=timeout)
        except BaseException:
            with suppress(ProcessLookupError):
                os.killpg(p.pid, signal.SIGKILL)
            raise
    require(not cancel or not Path(cancel).exists(), 'project check cancelled')
    return p.returncode, out


def check_suite(project, snapshot, output, kind, mutations=None, production=(), proofs=()):
    results = {}
    claims = {}
    timer = time.monotonic()
    with output.open('xb') as record:
        def log(line):
            record.write((line + '\n').encode('utf-8'))
        def command(label, cmd, cwd, stdin=b''):
            start = time.monotonic()
            code, actual = execute(cmd, cwd, project.get('timeout', 3600), stdin, label == 'setup')
            log(f'[{label}] $ {cmd}')
            record.write(actual)
            log(f'\nexit={code} seconds={time.monotonic()-start:.3f}')
            return code, actual
        def copy(parent):
            path = Path(parent).resolve() / 'work'
            snap('export', snapshot, path)
            if project.get('setup'):
                code, _ = command('setup', project['setup'], path)
                require(not code, 'scratch setup failed')
            return path
        log('snapshot: ' + snapshot)
        with tempfile.TemporaryDirectory() as tmp:
            cwd = copy(tmp)
            for key in COMMANDS:
                if key not in project['commands'] or (kind == 'red' and key != 'test'):
                    continue
                cmd = project['commands'][key]
                code, actual = command(key, cmd, cwd)
                results[key] = code
                if key == 'test' and kind == 'baseline':
                    results['repeat'] = command('repeat', cmd, cwd)[0]
                if key == 'version':
                    results['runtime'] = digest(actual)
        for name in proofs:
            with tempfile.TemporaryDirectory() as tmp:
                label = 'proof:' + name
                code, actual = command(label, project['proofs'][name], copy(tmp))
                require(not code and actual.strip(), f'{label} failed or produced no evidence; see {output}')
                results[label] = code
        if kind in ('probe', 'audit'):
            if kind == 'audit':
                require(not any(v for k, v in results.items() if k != 'runtime'), 'final suite failed; see ' + str(output))
            return results, claims
        if kind == 'red':
            require(results['test'] != 0, 'expected failing red suite; do not write code yet')
            return results, claims
        if kind == 'build':
            require(not any(v for k, v in results.items() if k != 'runtime'), 'build or checks failed; see ' + str(output))
        tool = project.get('mutation', 'manual')
        if tool != 'manual':
            with tempfile.TemporaryDirectory() as tmp:
                paths = production if kind == 'build' else strings(project['sample'], 'sample')
                require(paths, 'mutation file list empty')
                results['mutation'] = command('mutation', tool, copy(tmp), ('\n'.join(paths) + '\n').encode('utf-8'))[0]
        else:
            require(isinstance(mutations, list) and mutations, 'supply exact edits for manual mutation')
            seen = set()
            for i, edit in enumerate(mutations, 1):
                require(isinstance(edit, list) and len(edit) in (3, 4), 'mutation needs [path,before,after,optional claim]')
                filename, old, new = edit[:3]
                require(isinstance(new, str) and text(old) and old != new and (filename, old, new) not in seen, 'duplicate or ineffective mutation')
                seen.add((filename, old, new))
                require(kind == 'baseline' or filename in production, 'mutate changed production files only')
                key = f'M{i}'
                with tempfile.TemporaryDirectory() as tmp:
                    cwd = copy(tmp)
                    target = cwd / relative(filename)
                    require(target.is_file() and target.resolve() == target.absolute(), 'invalid mutation file')
                    source = target.read_bytes()
                    require(source.count(old.encode()) == 1, f'{key} expected exactly one occurrence in {filename}')
                    log(f'{key} ' + json.dumps(edit[:3], ensure_ascii=False))
                    target.write_bytes(source.replace(old.encode(), new.encode()))
                    code, _ = command(key, project['commands']['test'], cwd)
                    if code == 0:
                        results[key] = 'survived'
                        if kind == 'build' and len(edit) == 4:
                            claims[key] = text(edit[3])
                    else:
                        results[key] = 'failed run, reviewer must verify a behavior test failed'
            with tempfile.TemporaryDirectory() as tmp:
                results['restore'] = command('restore', project['commands']['test'], copy(tmp))[0]
        log(f'total seconds={time.monotonic()-timer:.3f}')
    return results, claims


def supervised_command(parent, closed, command):
    require(os.getsid(0) == os.getpid(), 'supervised command needs its own session')
    if os.getppid() != parent or closed.exists():
        return 124
    child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        while os.getppid() == parent and not closed.exists():
            try:
                output, _ = child.communicate(timeout=0.25)
                sys.stdout.buffer.write(output)
                return child.returncode
            except subprocess.TimeoutExpired:
                continue
    finally:
        if child.returncode is None or os.getppid() != parent or closed.exists():
            os.killpg(os.getpid(), signal.SIGKILL)


if __name__ == '__main__':
    sys.exit(supervised_command(int(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]))
