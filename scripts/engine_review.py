import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

from engine_files import HERE, content, digest, encode, read, require, write


RULES = ('rules-check',)
PLANNING = ('spec-comprehension', 'plan-comprehension', 'scope')
EXTRA = {
    'scope': 'scope clarity assumptions code-fit rules risk design coverage order test-plan consistency',
    'test-first': 'test-first test-quality',
    'correctness': 'correctness tests-and-mutation side-effects design-and-hacks',
    'done-table': 'done-table done-findings done-runs done-tasks',
}
NO_SETUP = (*PLANNING, 'done-table', 'paraphrase')
INVENTORY = ('correctness', 'tests-and-mutation', 'side-effects', 'design-and-hacks', 'drift', 'requirement-audit',
             'done-table', 'done-findings', 'done-runs', 'done-tasks')


MEDIUM = {
    'scope': 'scope clarity assumptions code-fit rules risk design',
    'coverage': 'coverage order test-plan consistency',
    'correctness': 'correctness side-effects',
    'tests-and-mutation': 'tests-and-mutation design-and-hacks',
    'done-table': 'done-table done-findings',
    'done-runs': 'done-runs done-tasks',
}


def lenses(role, size):
    if size == 'S':
        return EXTRA.get(role, role).split()
    if size == 'M':
        return MEDIUM.get(role, role).split()
    return [role]


def assign(roles, size):
    if size == 'S':
        return roles
    selected = []
    assigned = set()
    for role in roles:
        for lens in lenses(role, 'S'):
            if lens not in assigned:
                assigned.update(lenses(lens, size))
                selected.append(lens)
    return selected


class Budget:
    def __init__(self, limit):
        self.remaining = limit
        self.lock = Lock()

    def reserve(self):
        with self.lock:
            if self.remaining is None:
                return True
            if self.remaining == 0:
                return False
            self.remaining -= 1
            return True


def decode(answer):
    lines = answer.strip().splitlines()
    require(lines and lines[-1] == 'END OF REVIEW', 'missing final marker')
    raw = '\n'.join(lines[:-1]).strip()
    if raw.startswith('```json\n') and raw.endswith('\n```'):
        raw = raw[8:-4]

    def unique(pairs):
        data = dict(pairs)
        require(len(data) == len(pairs), 'duplicate JSON field')
        return data

    return json.loads(raw, object_pairs_hook=unique)


def reconcile_retry(first, retry):
    if not isinstance(first, dict):
        return
    order = ('passed', 'not shown', 'failed')
    if isinstance(first.get('rows'), dict):
        for key, previous in first['rows'].items():
            if key not in retry.get('rows', {}):
                continue
            if (isinstance(previous, list) and len(previous) == 2 and previous[0] in order
                    and isinstance(previous[1], str) and previous[1].strip()
                    and order.index(previous[0]) > order.index(retry['rows'][key][0])):
                retry['rows'][key] = previous
    for field in ('build', 'tests'):
        if field in retry and first.get(field) in order and order.index(first[field]) > order.index(retry[field]):
            retry[field] = first[field]
    if first.get('verdict') in ('STOP', 'FIX') or first.get('comparison') == 'DIFFERS':
        raise ValueError('malformed first report contains an adverse decision; review both attempts')
    for item in first.get('findings') or ():
        require(isinstance(item, dict) and item.get('severity') == 'minor',
                'first report contains unresolved findings; review both attempts')
    for key, positive in [('claims', 'valid'), ('fixes', 'resolved')]:
        if isinstance(first.get(key), dict):
            require(all(v == positive for v in first[key].values()), 'unresolved prior '+key)
    if first.get('survivors'):
        require(first['survivors'] == retry.get('survivors'), 'unresolved prior survivors')


def validate(answer, contract):
    obj = decode(answer)
    require(isinstance(obj, dict) and obj.get('verdict') in ('PASS', 'FIX', 'STOP'), 'invalid verdict')
    require('role' not in obj or obj['role'] == contract.get('role'), 'wrong reviewer role')
    for key in ('fixes', 'claims', 'rows', 'comparison'):
        assigned = 'check' if key == 'comparison' else key
        require(key not in obj or assigned in contract, 'unassigned result: ' + key)
    require(isinstance(obj.get('evidence'), str) and obj['evidence'].strip(), 'missing evidence')
    require(isinstance(obj.get('findings'), list), 'missing findings')
    for item in obj['findings']:
        require(isinstance(item, dict) and item.get('severity') in ('minor', 'major', 'blocker'), 'invalid severity')
        require(all(isinstance(item.get(k), str) and item[k].strip() for k in ('where', 'problem', 'evidence')), 'incomplete finding')
    if contract.get('paraphrase'):
        require(isinstance(obj.get('paraphrase'), str) and obj['paraphrase'].strip(), 'missing paraphrase')
    if contract.get('check'):
        require(obj.get('comparison') in ('MATCHES', 'DIFFERS'), 'missing comparison')
    if 'rows' in contract:
        require(isinstance(obj.get('rows'), dict) and set(obj['rows']) == set(contract['rows']), 'wrong audit row set')
        for pair in obj['rows'].values():
            require(isinstance(pair, list) and len(pair) == 2 and pair[0] in ('passed', 'failed', 'not shown') and
                    isinstance(pair[1], str) and pair[1].strip(), 'invalid audit result or evidence')
        for key in ('build', 'tests'):
            require(obj.get(key) in ('passed', 'failed', 'not shown'), 'missing ' + key + ' result')
    if contract.get('claims') == {} and obj.get('claims') == []:
        obj['claims'] = {}
    if contract.get('role') in INVENTORY:
        require('survivors' in obj, 'explicit survivor inventory required')
    for key, choices in [('fixes', ('resolved', 'partly resolved', 'not resolved')), ('claims', ('valid', 'invalid'))]:
        if key in contract:
            require(isinstance(obj.get(key), dict) and set(obj[key]) == set(contract[key]), 'wrong ' + key + ' set')
            require(all(x in choices for x in obj[key].values()), 'invalid ' + key + ' answer')
    if 'survivors' in obj:
        require(isinstance(obj['survivors'], dict), 'unexpected survivors')
        for key, value in obj['survivors'].items():
            require(re.fullmatch('S[0-9]+', key) and isinstance(value, str) and value.strip(), 'invalid survivor')
        if contract.get('role') not in INVENTORY:
            planning = contract.get('role') in EXTRA['scope'].split()
            adverse = obj['verdict'] == 'FIX' and any(f['severity'] != 'minor' for f in obj['findings'])
            require(planning and adverse and 'planning_evidence' not in obj, 'unexpected survivors')
            obj['planning_evidence'] = obj.pop('survivors')
    return obj


def blockers(obj):
    return (obj['verdict'] != 'PASS' or any(x['severity'] != 'minor' for x in obj['findings'])
            or obj.get('comparison') == 'DIFFERS' or any(x != 'resolved' for x in obj.get('fixes', {}).values())
            or any(x != 'valid' for x in obj.get('claims', {}).values()))


def verify_ledger(repo, records, count=None, expected=None):
    ledger = records / 'goldfish-runs.tsv'
    data = ledger.read_bytes()
    if expected:
        require(digest(data) == expected, 'ledger changed outside the engine')
    header, *lines = data.splitlines(keepends=True)
    fields = header.decode('utf-8').strip().split('\t')
    require(len(fields) == 16 and lines, 'invalid review ledger')
    if count is not None:
        require(len(lines) == count, 'unexpected number of reviewer runs')
    prefix = header
    ready = None
    rows = {}
    for line in lines:
        cells = line.decode('utf-8').rstrip('\n').split('\t')
        require(len(cells) == 16, 'invalid review row')
        row = dict(zip(fields, cells))
        require(row['ledger_sha256_before'] == digest(prefix), 'broken review chain')
        prefix += line
        path = repo / row['report']
        require(path.parent.resolve() == records.resolve() and path.name not in rows, 'wrong or duplicate report')
        require(not path.is_symlink() and digest(path.read_bytes()) == row['report_sha256'], f'report changed: {path}')
        log = path.with_name(path.name + '.log')
        details = log.read_bytes().splitlines(keepends=True)
        inputs = b''.join(s for s in details if s.startswith((b'== input:', b'== diff:', b'== chain:')))
        require(digest(inputs) == row['inputs_sha256'], f'input log changed: {log}')
        command = (row['cmd_sha256'], row['settings_sha256'])
        if path.name.startswith('0-ready') and row['result'] == 'ok':
            require(read(path).strip() == 'ready\nEND OF REVIEW', 'invalid readiness proof')
            ready = command
        else:
            require(command == ready, 'no matching readiness proof')
        rows[path.name] = row
    require(ready, 'missing ready run')
    return rows


def prompt(role, contract, folder, inputs, previous, task):
    definitions = read(HERE.parent / 'references/engine-review.md')
    common, sections = definitions.split('\n## Lenses\n')
    common, inventory = common.split('\n## Mutation inventory\n')
    if 'survivors' in contract:
        common += '\n' + inventory
    elif role in EXTRA['scope'].split() or role in PLANNING:
        common += '\nPlanning only: check the proposed behavior against the current repository. Do not implement or mutate a proposed solution. Express a hypothetical gap as a finding, not a production result.'
    labels = lenses(role, contract['size'])
    if previous:
        labels.append('fix-recheck')
    instructions = dict(re.findall(r'^- ([a-z-]+): (.+)$', sections, re.M))
    lines = [common, f'Project rules: {folder.parent}/RULES.md. Change: {folder}.']
    if task:
        lines.append('Task: ' + task)
    if contract['size'] != 'S' and role not in ('spec-comprehension', 'plan-comprehension', 'paraphrase'):
        lines.append('Check the named release proofs for this scope. They are expected to run after implementation, not on the starting project. Check downstream consumers, compatibility, failure and rollback evidence where relevant. Local fixtures and offline plans only; never apply infrastructure or touch shared data.')
    if role in ('test-first', 'test-quality'):
        lines.append('Red stage: the implementation does not yet exist. Review the submitted tests and stubs only. Do not write or mutate a trial solution. Describe a missing behavior check as a finding with a counterexample. No claims or survivors fields at red; they are reserved for actual production code.')
    if role not in ('spec-comprehension', 'plan-comprehension', 'paraphrase'):
        lines.append('Main diff: git diff HEAD~1 HEAD')
    for path in inputs:
        lines.append(f'- .goldfish-inputs/{path.name}')
    lines.extend(label + ': ' + instructions[label] for label in labels)
    lines.append('RECEIPT CONTRACT: ' + encode(contract).decode('utf-8'))
    return '\n'.join(lines) + '\n'


def review_round(folder, base, snapshot, stem, roles, inputs, jobs, auto, previous=None,
                 rows=None, claims=None, diff=None, task=None, chain=None, size='S', budget=None):
    records = folder / 'reviews'
    spec = records / f'{stem}-paraphrase-spec.md'
    if auto and any('comprehension' in role for role in roles):
        write(spec, content(snapshot, folder / 'spec.md'))
    previous = previous or {}
    def launch(role, tag, files, contract, fix=False):
        brief = records / f'{stem}-{tag}-brief.md'
        args = [HERE / 'goldfish.sh', '--base', base]
        if role in NO_SETUP or role in EXTRA['scope'].split() or role in EXTRA['done-table'].split():
            args.append('--no-setup')
        virtual = []
        for left in dict.fromkeys([diff, previous.get('snapshot') if fix else None]):
            if left:
                args.extend(['--diff', left])
                virtual.append(Path(f'diff-{left[:12]}-{snapshot[:12]}.txt'))
        if chain:
            args.extend(['--chain', chain])
            virtual.append(Path('chain.txt'))
        expected = dict(contract, role=role, size=size)
        body = prompt(role, expected, folder, files + virtual, fix, task)
        if brief.exists():
            require(read(brief) == body, 'brief changed during resume')
        else:
            write(brief, body)
        prior = None
        for suffix in ('', '-a2'):
            report = records / f'{stem}-{tag}{suffix}-report.md'
            if not report.exists():
                if budget is not None and not budget.reserve():
                    return None
                rc = subprocess.run([*args, brief, report, snapshot, *files]).returncode
                require(rc in (0, 1) and report.is_file(), f'could not run {report}')
            raw = read(report)
            require(not raw.startswith('REVIEW DID NOT RUN: native session stopped'), 'native session stopped; no fallback')
            require(not raw.startswith('REVIEW DID NOT RUN: Claude subscription required'),
                    'Claude subscription required; stop and check the sign-in')
            try:
                obj = validate(raw, expected)
            except (ValueError, TypeError) as err:
                if suffix:
                    raise ValueError(f'{report}: {err}; both attempts unusable, stop') from err
                if not raw.startswith('REVIEW DID NOT RUN'):
                    try:
                        prior = decode(raw)
                    except json.JSONDecodeError:
                        prior = None
                continue
            reconcile_retry(prior, obj)
            return {'report': report.name, 'brief': brief.name, 'group': role, 'answer': obj}
        raise RuntimeError('unreachable')
    def group(role, fix):
        name = role
        contract = {}
        files = list(inputs)
        if claims is not None and (role == 'claim-check' or 'tests-and-mutation' in lenses(role, size)):
            contract['claims'] = {key: 'valid or invalid' for key in claims}
        if role in INVENTORY:
            contract['survivors'] = {}
        if rows is not None:
            contract['rows'] = {key: ['result', 'evidence'] for key in rows}
        if fix:
            name = 'fix-recheck-' + role
            contract['fixes'] = {key: 'resolved, partly resolved or not resolved' for key in previous['fixes'][role]}
            files += [records / p for p in previous['sources'][role]]
        if role.endswith('-comprehension'):
            contract['paraphrase'] = True
        result = launch(role, name, files, contract, fix)
        if result is None:
            return None
        reports = [result]
        if auto and contract.get('paraphrase'):
            check = launch('paraphrase', 'paraphrase-' + name, [records / result['report'], spec], {'check': role})
            if check is None:
                return None
            check['group'] = role
            reports.append(check)
        return reports
    queue = [(role, False) for role in roles] + [(role, True) for role in previous.get('fixes', {})]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(group, *pair) for pair in queue]
        results = [future.result() for future in futures]
    if any(result is None for result in results):
        return None
    return [item for result in results for item in result]
