import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from engine_files import (ARTIFACTS, HERE, call, changed, check_suite, content, design_files, digest,
                          encode, project_files, read, relative, require, snap, text, write)
from engine_review import PLANNING, RULES, Budget, assign, blockers, review_round, verify_ledger


PHASES = {
    'RULES': ('0-rules', RULES), 'PLAN': ('1-combined', PLANNING), 'RED': ('4a', ('test-first',)),
    'BUILD': ('4b', ('correctness',)), 'DRIFT': ('5-drift', ('drift',)),
    'AUDIT': ('5-audit', ('requirement-audit',)), 'DONE': ('5-done', ('done-table',)),
}
PROFILE = ('project.json', 'RULES.md', 'goldfish.conf')


def fingerprint():
    paths = [HERE / name for name in ('engine.py', 'engine_files.py', 'engine_review.py', 'snap.sh',
                                      'goldfish.sh', 'session.py', 'subscription.py', 'ledger.py', 'brief.py')]
    paths += [HERE.parent / 'references' / name for name in ('engine-review.md', 'engineering-standards.md', 'reviewer-briefs.md')]
    return digest(encode([digest(path.read_bytes()) for path in paths]))


def clean(value):
    return str(value).replace('|', '\\|').replace('\n', '<br>')


def control_name(folder):
    return 'refs/spec-gates-engine/' + digest(str(folder).encode('utf-8'))


def read_state(folder):
    return json.loads(call('git', 'cat-file', 'blob', control_name(folder)))


def save_state(folder, state):
    blob = call('git', 'hash-object', '-w', '--stdin', data=encode(state))
    call('git', 'update-ref', control_name(folder), blob)


def file_hash(path):
    require(path.is_file() and not path.is_symlink(), f'missing or linked evidence: {path}')
    return digest(path.read_bytes())


def mutation_key(edit):
    require(isinstance(edit, list) and len(edit) in (3, 4), 'invalid manual mutation')
    return digest(encode(edit[:3]))


def fix_evidence(project, phase, mutations, claims):
    if phase == 'RULES':
        if project.get('mutation', 'manual') == 'manual' and project.get('sample'):
            project = dict(project, sample=sorted(map(mutation_key, project['sample'])))
        return digest(encode(project))
    if mutations is None:
        return None
    edits = {}
    for edit in mutations:
        key = mutation_key(edit)
        edits[key] = text(edit[3]) if len(edit) == 4 and key in claims else None
    return digest(encode(edits))


class Change:
    def __init__(self, folder, state):
        self.folder = folder
        self.specs = folder.parent
        self.records = folder / 'reviews'
        self.s = state
        self.profile = self.specs / 'project.json'
        self.ledger = self.records / 'goldfish-runs.tsv'
        self.design = self.records / 'design.json'
        self.status = folder / 'status.md'
        self.done = folder / 'done.md'

    def verify(self):
        s = self.s
        require(s['kit'] == fingerprint(), 'workflow changed; stop for owner review')
        require(file_hash(self.status) == s['status_hash'], 'status changed outside the engine')
        if s.get('active'):
            self.check_pins()
        for name, sha in s['sealed'].items():
            path = self.records / name
            require(file_hash(path) == sha, f'changed evidence: {name}')
        if s.get('ledger'):
            verify_ledger(Path.cwd(), self.records, expected=None if s.get('active') else s['ledger'])
            require(digest(self.ledger.read_bytes()[:s['ledger_size']]) == s['ledger'], 'earlier ledger changed')
        if s.get('done_hash'):
            require(file_hash(self.done) == s['done_hash'], 'done record changed')
        pinned = s['clean'] or s.get('active') or s.get('pending') or s.get('blocked')
        if s.get('project') and (s['phase'] != 'RULES' or pinned or s.get('prior_rules')):
            require(file_hash(self.profile) == s['project'], 'project rules changed; owner approval and new rules gate required')
        if s.get('design') and (s['phase'] != 'PLAN' or pinned):
            require(file_hash(self.design) == s['design'], 'design changed; stop and re-gate, do not continue')
        if s.get('edits_hash') and pinned:
            task = s['tasks'][-1][0]
            require(file_hash(self.records / f'{task}.json') == s['edits_hash'], 'mutation inputs changed during review')

    def status_text(self):
        s = self.s
        lines = [f'# {self.folder.name}', f'Size: {s["size"]}   Decide: {s["decide"]}', f'Current step: {s["phase"]}',
               'Start snapshot: ' + s['start'], 'Approved snapshot: ' + s['approved'],
               f'Reviewer runs: {s.get("count",0)}', 'Result so far: ' + s.get('result', 'in progress'),
               '## Task snapshots', '| Task | Task base | Red snapshot | Task end |', '|---|---|---|---|']
        lines += ['| ' + ' | '.join(row) + ' |' for row in s['tasks']]
        lines += ['## Approved snapshots', *[f'{r[0]}\t{r[4]}' for r in s['gates']], '## Gates',
                  '| Gate stem | Left side | Verdict | Rounds | Reviewed snapshot of last pass | Gate report |', '|---|---|---|---|---|---|']
        lines += ['| ' + ' | '.join(map(str, row)) + ' |' for row in s['gates']]
        lines += ['## Decisions', *s['decisions'], '## Reviews', *s['history']]
        if s.get('pending'):
            lines += ['## Awaiting owner', s['pending']['reason'], s['pending']['id']]
        return '\n'.join(lines) + '\n'

    def save(self):
        write(self.status, self.status_text())
        self.s['status_hash'] = file_hash(self.status)
        save_state(self.folder, self.s)

    def check_pins(self):
        for name, expected in self.s['active']['pins'].items():
            require(file_hash(Path(name)) == expected, 'input changed during review: ' + name)

    def seal(self):
        s = self.s
        for path in self.records.iterdir():
            if path == self.ledger or path == self.design or re.fullmatch(r'T\d+\.json', path.name):
                continue
            if path.is_file():
                sha = file_hash(path)
                require(s['sealed'].setdefault(path.name, sha) == sha, 'changed evidence: ' + path.name)
        rows = verify_ledger(Path.cwd(), self.records)
        s.update(ledger=file_hash(self.ledger), ledger_size=self.ledger.stat().st_size, count=len(rows))
        return rows

    def question(self, reason, action, snapshot):
        self.seal()
        key = digest(encode([action, reason, snapshot, self.s.get('project'), self.s['history'], self.s['sealed']]))[:16]
        self.s['pending'] = {'reason': reason, 'action': action, 'snapshot': snapshot, 'id': key}
        self.save()
        return self.waiting()

    def waiting(self):
        p = self.s['pending']
        return f'APPROVAL {p["id"]}: {p["reason"]} Only after an explicit user answer: approve {self.folder.name} --for {p["id"]} --answer "exact answer"'

    def approve(self, args):
        s = self.s
        p = s.get('pending')
        require(p and p['id'] == args.decision, 'wrong or expired approval')
        require(not changed(p['snapshot'], snap('take')), 'work changed while awaiting approval')
        require(args.answer.strip().lower() in ('yes', 'approve', 'approved', 'accept', 'accepted'), 'explicit affirmative answer required')
        s['decisions'].append(f'by user: {p["reason"]} — {args.answer.strip()} ({p["id"]})')
        action = p['action']
        del s['pending']
        if action in ('replace-policy', 'adopt-policy'):
            require(file_hash(self.profile) == s['project'], 'project changed during approval')
            s['prior_rules'] = s['project']
            s['rules_written'] = action == 'replace-policy'
        elif action == 'accept-baseline':
            s['baseline_accepted'] = s['baseline_key']
        elif action == 'extend':
            s['limit'] += 1
        elif action == 'confirm':
            self.advance_clean()
        elif action == 'restrictions':
            s['accepted_design'] = s['design']
        self.save()
        return self.next_action()

    def next_action(self):
        s = self.s
        if s.get('pending'):
            return self.waiting()
        if s.get('blocked'):
            return 'STOP: ' + s['blocked']
        if s.get('active'):
            return f'CONTINUE {self.folder.name}: resume the same round with run; no edits or approvals yet.'
        if s.get('fixes'):
            return 'FIX ' + s['phase'] + ': ' + s['history'][-1]
        if s['clean']:
            return f'Run the {s["phase"]} confirmation round without changing any inputs.'
        if s['phase'] == 'PLAN':
            return 'Write ' + str(self.design) + ' and run again.'
        if s['phase'] in ('RED', 'BUILD'):
            task = s['tasks'][-1][0]
            return s['phase'] + ' ' + task + (': write tests and a bare stub only.' if s['phase'] == 'RED' else f': implement, then supply {self.records}/{task}.json for manual mutations.')
        return s.get('result', s['phase'] + ': run again')

    def baseline(self, project, snapshot, stem):
        s = self.s
        listing = subprocess.check_output(['git', 'ls-tree', '-r', '-z', snapshot]).split(b'\0')
        prefix = os.fsencode(self.specs) + b'/'
        outside = digest(b'\0'.join(entry for entry in listing if not entry.partition(b'\t')[2].startswith(prefix)))
        key = digest(encode([outside, s['project'], s['kit'], s['reviewer'], os.environ.get('PATH', '')]))
        s['baseline_key'] = key
        target = self.fresh_file(stem, 'baseline.txt')
        reuse = False
        if 'version' in project['commands']:
            for prior in sorted(self.specs.glob('[0-9]*-*'), reverse=True):
                if prior == self.folder or not (prior / 'reviews').is_dir():
                    continue
                if subprocess.run(['git', 'show-ref', '--verify', '--quiet', control_name(prior)]).returncode:
                    continue
                old = read_state(prior)
                if old.get('baseline_key') != key or not any(g[0] == '0-rules' for g in old['gates']) or old.get('baseline_accepted'):
                    continue
                old_file = prior / 'reviews' / old['baseline']
                if not old_file.is_file() or file_hash(old_file) != old['sealed'].get(old_file.name):
                    continue
                if subprocess.run(['git', 'cat-file', '-e', old['baseline_snapshot']], stderr=subprocess.DEVNULL).returncode:
                    continue
                probe = self.records / (stem + '-runtime.txt')
                result, _ = check_suite(dict(project, commands={'version': project['commands']['version']}), snapshot, probe, 'probe')
                if result['version'] or result['runtime'] != old['baseline_result']['runtime']:
                    break
                write(target, f'Copied from {prior.name}/{old_file.name} on {old["baseline_snapshot"]}\n'.encode() + old_file.read_bytes())
                s['reuse'] = prior.name
                print('Baseline reused from ' + prior.name + '; fresh rules review required.')
                result = old['baseline_result']
                reuse = True
                break
        if not reuse:
            result, _ = check_suite(project, snapshot, target, 'baseline', project.get('sample'))
        s.update(baseline=target.name, baseline_snapshot=snapshot, baseline_result=result,
                 baseline_round=stem, baseline_profile=s['project'])
        issues = [k for k, v in result.items() if v == 'survived' or isinstance(v, int) and v]
        if issues:
            return self.question('Accept only these existing baseline issues, or stop: ' + ', '.join(issues) + f'. See {target}.', 'accept-baseline', snapshot)

    def fresh_file(self, stem, extension):
        path = self.records / f'{stem}-{extension}'
        n = 1
        while path.exists():
            n += 1
            path = self.records / f'{stem}-take{n}-{extension}'
        return path

    def inputs(self, phase, snapshot, stem, project, mutations):
        s = self.s
        if phase == 'RULES':
            return [self.records / s['baseline']]
        if phase == 'PLAN':
            return []
        if phase in ('RED', 'BUILD'):
            out = self.fresh_file(stem, 'output.txt')
            task = s['tasks'][-1][0]
            if phase == 'RED':
                check_suite(project, snapshot, out, 'red')
                return [out]
            production = sorted(changed(s['tasks'][-1][1], snapshot).intersection(s['schedule'][len(s['tasks']) - 1]['files']))
            targets = s['schedule'][len(s['tasks']) - 1].get('proofs', [])
            result, claims = check_suite(project, snapshot, out, 'build', mutations, production, targets)
            missing = [k for k, v in result.items() if v == 'survived' and k not in claims]
            require(not missing and not result.get('restore') and not result.get('mutation'),
                    f'failed mutation control or unclaimed survivors: {missing}; see {out}')
            s['claims'] = claims
            s['mutation_run'] = {'output': out.name, 'results': result}
            evidence = self.records / f'{stem}-mutation-claims.md'
            write(evidence, encode(claims))
            return [out, evidence, self.records / s['baseline']]
        if phase == 'DRIFT':
            return []
        if phase == 'AUDIT':
            write(self.done, self.table({}))
            path = self.records / f'{stem}-table.md'
            write(path, self.done.read_bytes())
            inputs = [path, self.records / s['baseline']]
            if project.get('proofs'):
                evidence = self.fresh_file(stem, 'proofs.txt')
                targets = sorted(project['proofs'])
                check_suite(project, snapshot, evidence, 'audit', proofs=targets)
                s['release_proofs'] = {'names': targets, 'file': evidence.name}
                inputs.append(evidence)
            return inputs
        require(file_hash(self.done) == s['done_hash'], 'done record changed')
        chain = self.records / (stem + '-approved.tsv')
        write(chain, ''.join(f'{r[0]}\t{r[4]}\n' for r in s['gates']))
        s['chain'] = chain.name
        bundle = self.records / f'{stem}-inputs'
        bundle.mkdir(exist_ok=True)
        require(bundle.resolve() == bundle.absolute(), 'linked review inputs')
        for source in (self.status, self.ledger):
            write(bundle / source.name, source.read_bytes())
        inputs = [bundle / self.status.name, self.done, bundle / self.ledger.name]
        if s.get('release_proofs'):
            inputs.append(self.records / s['release_proofs']['file'])
        inputs += [self.records / name for name in s['sealed'] if name.endswith(('-report.md', '-brief.md', '.log', '-gate.md', '-mutation-claims.md'))]
        return inputs

    def table(self, results):
        lines = ['# Done', '| Requirement | Core? | Task | Expected proof | Reviewer result | Reviewer evidence |', '|---|---|---|---|---|---|']
        for row, (mark, proof) in self.s['mapping'].items():
            result, evidence = results.get(row, ('', ''))
            owners = dict.fromkeys(pair.partition('/')[0] for pair in proof.split(', '))
            lines.append('| ' + ' | '.join(map(clean, [row, mark, ', '.join(owners), proof, result, evidence])) + ' |')
        return '\n'.join(lines) + '\n'

    def check_scope(self, phase, start, snapshot):
        files = changed(start, snapshot)
        if phase == 'RULES':
            allowed = {str(self.specs / name) for name in PROFILE}
        elif phase == 'PLAN':
            allowed = {str(self.folder / name) for name in ARTIFACTS}
        elif phase in ('RED', 'BUILD'):
            item = self.s['schedule'][len(self.s['tasks'])-1]
            allowed = set(item['files'] + item['tests'])
            if phase == 'RED':
                require(files.intersection(item['tests']), 'RED needs test changes')
            else:
                require(changed(self.s['tasks'][-1][2], snapshot).intersection(item['files']), 'BUILD needs implementation changes')
        else:
            allowed = set()
        require(files <= allowed, 'unexpected changed files: ' + str(files-allowed))

    def prepare(self):
        s = self.s
        phase = s['phase']
        gate = PHASES[phase][0]
        if phase in ('RED', 'BUILD'):
            gate += '-' + s['tasks'][-1][0]
        stem = f'{gate}-r{s["round"]}'
        if phase == 'RULES' and not self.profile.exists():
            return 'Write ' + str(self.profile) + ' and run again.'
        require(not self.profile.is_symlink(), 'linked project profile')
        profile = self.profile.read_bytes()
        project_hash = digest(profile)
        if s.get('prior_rules') or phase != 'RULES' or s['clean']:
            require(project_hash == s['project'], 'project rules changed; owner approval and new rules gate required')
        project = json.loads(profile.decode('utf-8'))
        if phase == 'RULES' and not s['clean']:
            documents = project_files(project, self.specs)
            require(s['size'] == 'S' or project.get('proofs'), 'M and L changes need named project proofs')
            s['project'] = project_hash
            for path, value in documents.items():
                if path.exists() and not s.get('rules_written'):
                    require(read(path) == value, 'existing rules differ; do not overwrite, use the migration protocol')
                write(path, value)
            s['rules_written'] = True
        if phase == 'PLAN' and not s['clean']:
            if not self.design.exists():
                return self.next_action()
            design = json.loads(read(self.design))
            docs, mapping = design_files(design, s['request'], self.folder, project.get('proofs', {}))
            if 'mapping' in s:
                require(all(k in mapping and mapping[k][0] == v[0] for k, v in s['mapping'].items()), 'cannot remove or reclassify an existing requirement')
            for path, value in docs.items():
                write(path, value)
            s.update(design=file_hash(self.design), schedule=design['tasks'], mapping=mapping)
        mutations = None
        if phase == 'BUILD' and project.get('mutation', 'manual') == 'manual':
            source = self.records / (s['tasks'][-1][0] + '.json')
            if not source.is_file():
                return self.next_action()
            require(not source.is_symlink(), f'linked evidence: {source}')
            data = source.read_bytes()
            if s['clean']:
                require(digest(data) == s['edits_hash'], 'mutation edits changed during confirmation')
            s['edits_hash'] = digest(data)
            mutations = json.loads(data.decode('utf-8'))
        snapshot = snap('take')
        base = s['tasks'][-1][1] if phase in ('RED', 'BUILD') else s['approved']
        self.check_scope(phase, base, snapshot)
        if s.get('fixes'):
            for age, (prior, tree, inputs, claims) in enumerate(reversed(s['rejected'])):
                if phase != 'RULES' and changed(tree, snapshot):
                    continue
                if inputs != fix_evidence(project, phase, mutations, claims):
                    continue
                require(age > 0, 'fix the open issues before requesting a re-check')
                s['blocked'] = f'repeated inputs rejected at {prior}; owner or re-gate required'
                self.save()
                return self.next_action()
        elif s['clean']:
            require(not changed(s['last'], snapshot), 'confirmation must review unchanged artifacts')
        if phase == 'PLAN' and not s['clean']:
            decisions = design.get('unverified', []) + design.get('after_release', [])
            if decisions and s.get('accepted_design') != s['design']:
                return self.question('Accept these unverified or after-release checks: ' + str(decisions), 'restrictions', snapshot)
        if phase == 'RULES' and (s.get('baseline_round') != stem or s.get('baseline_profile') != s['project']):
            stop = self.baseline(project, snapshot, stem)
            if stop:
                return stop
        files = self.inputs(phase, snapshot, stem, project, mutations)
        claims = [mutation_key(edit) for i, edit in enumerate(mutations or [], 1) if f'M{i}' in s['claims']]
        evidence = fix_evidence(project, phase, mutations, claims)
        pinned = list(files)
        if phase == 'DONE':
            pinned.append(self.records / s['chain'])
        s['active'] = {'snapshot': snapshot, 'base': base, 'stem': stem, 'gate': gate, 'files': [str(f) for f in files],
                     'evidence': evidence, 'claims': claims, 'pins': {str(f): file_hash(f) for f in pinned}}
        self.save()

    def checkpoint(self):
        self.verify()
        self.seal()
        self.save()
        return f'CONTINUE {self.folder.name}: resume the same round with run; no edits or approvals yet.'

    def run_round(self, budget):
        s = self.s
        a = s['active']
        phase = s['phase']
        gate, stem, base, snapshot = (a[k] for k in ('gate', 'stem', 'base', 'snapshot'))
        require(not changed(snapshot, snap('take')), 'work changed during review; stop')
        files = [Path(f) for f in a['files']]
        extra = {}
        task = None
        if phase == 'RULES':
            extra['diff'] = s['baseline_snapshot']
        if phase in ('RED', 'BUILD'):
            task = s['tasks'][-1][0]
        if phase == 'BUILD':
            extra.update(diff=s['tasks'][-1][2], claims=s['claims'])
        if phase == 'DRIFT':
            extra['diff'] = s['start']
        if phase == 'AUDIT':
            extra['rows'] = s['mapping']
        if phase == 'DONE':
            extra['chain'] = self.records / s['chain']
        parallel = phase == 'PLAN' or json.loads(read(self.profile)).get('parallel', False)
        size = s['size']
        roles = assign(PHASES[phase][1], size)
        reports = review_round(self.folder, base, snapshot, stem, roles, files,
                               s['jobs'] if parallel else 1, s['decide'] == 'auto',
                               s.get('previous'), task=task, size=size, budget=budget, **extra)
        if reports is None:
            return self.checkpoint()
        pending = {}
        for i, item in enumerate(reports):
            for key, value in item['answer'].get('survivors', {}).items():
                pending[f'{i+1}-{key}'] = value
        if pending and phase != 'DONE':
            claims = self.records / f'{stem}-supplement-mutation-claims.md'
            write(claims, encode(pending))
            checked = review_round(self.folder, base, snapshot, stem, ['claim-check'],
                                   [claims], 1, False, claims=pending, task=task, size=size, budget=budget)
            if checked is None:
                return self.checkpoint()
            reports += checked
        require(not changed(snapshot, snap('take')), 'working tree changed during review')
        self.check_pins()
        for name, sha in a['pins'].items():
            path = Path(name)
            if self.records in path.parents:
                s['sealed'][str(path.relative_to(self.records))] = sha
        lines = [f'# {stem}', 'Snapshot: ' + snapshot, 'Base: ' + base]
        fixes = {}
        sources = {}
        stop = bool(pending and phase == 'DONE')
        for item in reports:
            answer = item['answer']
            lines += ['## ' + item['report'], encode(answer).decode('utf-8')]
            mutation_role = 'correctness' if size == 'S' else 'tests-and-mutation'
            group = mutation_role if item['group'] == 'claim-check' else item['group']
            sources.setdefault(group, []).append(item['report'])
            if item['group'] == 'claim-check':
                sources[group].append(f'{stem}-supplement-mutation-claims.md')
            stop |= answer['verdict'] == 'STOP'
            if blockers(answer):
                keys = [f'{item["report"]}#{n}' for n, finding in enumerate(answer['findings'], 1)
                        if finding['severity'] in ('major', 'blocker')]
                fixes.setdefault(group, []).extend(keys or [item['report']])
        gatefile = self.records / f'{stem}-gate.md'
        write(gatefile, '\n\n'.join(lines) + '\n')
        rows = self.seal()
        for item in reports:
            row = rows[item['report']]
            require(row['result'] == 'ok' and row['base'] == base and row['snapshot'] == snapshot and
                    row['brief_sha256'] == file_hash(self.records / item['brief']), 'mismatched review receipt')
        s['history'].append(f'{stem}: {gatefile.name} ({len(reports)} reviews, {len(fixes)} groups open)')
        s['last'] = snapshot
        s['receipt'] = [gate, base, 'PASS', s['round'], snapshot, 'reviews/' + gatefile.name]
        del s['active']
        print(s['history'][-1], flush=True)
        locked_rules = phase == 'RULES' and s.get('prior_rules')
        if stop or (fixes and (locked_rules or phase in ('DRIFT', 'AUDIT', 'DONE'))):
            s['blocked'] = 'owner or re-gate required; ' + gatefile.name
            self.save()
            return self.next_action()
        if fixes:
            s.setdefault('rejected', []).append([stem, snapshot, a['evidence'], a['claims']])
            s.update(clean=0, fixes=fixes, previous={'snapshot': snapshot, 'fixes': fixes, 'sources': sources})
            s['round'] += 1
            s['fix_rounds'] += 1
            if s['fix_rounds'] > s['limit']:
                return self.question('Authorize one additional fix round for ' + stem, 'extend', snapshot)
            if s['decide'] == 'user' or s['decide'] == 'mixed' and phase in ('PLAN', 'RULES'):
                return self.question('Authorize fixes for ' + gatefile.name, 'authorize-fix', snapshot)
            self.save()
            return self.next_action()
        s.pop('fixes', None)
        s.pop('previous', None)
        if phase == 'BUILD':
            output = s['mutation_run']['output']
            ids = ', '.join(s['claims']) or 'none'
            extra_ids = ', '.join(pending) or 'none'
            s.setdefault('mutations', []).append(
                f'- {stem}: reviews/{output}; claimed survivors: {ids}; supplemental: {extra_ids}; judgments: reviews/{gatefile.name}'
            )
        if phase == 'AUDIT':
            s['audit'] = reports[0]['answer']
        if s['decide'] == 'user' or s['decide'] == 'mixed' and phase in ('PLAN', 'RULES'):
            return self.question('Approve ' + stem + (' and judge both paraphrases' if phase == 'PLAN' else '') + ' after reading ' + gatefile.name, 'confirm', snapshot)
        self.advance_clean()
        self.save()

    def advance_clean(self):
        s = self.s
        s['clean'] += 1
        needed = s['plan_clean'] if s['phase'] == 'PLAN' else s['other_clean']
        if s['phase'] in ('DRIFT', 'AUDIT'):
            needed = 1
        if s['clean'] < needed:
            s['round'] += 1
        else:
            self.close()

    def close(self):
        s = self.s
        phase = s['phase']
        s['gates'].append(s['receipt'])
        s.pop('rejected', None)
        s.update(approved=s['last'], clean=0, round=1, fix_rounds=0, limit=s['max_rounds'])
        if phase == 'RULES':
            s['phase'] = 'PLAN'
        elif phase == 'RED':
            s['tasks'][-1][2] = s['last']
            s['phase'] = 'BUILD'
        elif phase in ('PLAN', 'BUILD'):
            if phase == 'BUILD':
                s['tasks'][-1][3] = s['last']
                if 'edits_hash' in s:
                    name = s['tasks'][-1][0] + '.json'
                    require(file_hash(self.records / name) == s['edits_hash'], 'mutation inputs changed')
                    s['sealed'][name] = s.pop('edits_hash')
            if len(s['tasks']) < len(s['schedule']):
                s['phase'] = 'RED'
                s['tasks'].append([s['schedule'][len(s['tasks'])]['id'], s['last'], '-', '-'])
            else:
                s['phase'] = 'DRIFT'
        elif phase == 'DRIFT':
            s['phase'] = 'AUDIT'
        elif phase == 'AUDIT':
            a = s['audit']
            missed = [k for k, pair in a['rows'].items() if pair[0] != 'passed']
            failed = any(s['mapping'][k][0] == 'core' for k in missed) or a['build'] != 'passed' or a['tests'] != 'passed'
            s['verdict'] = 'FAILED' if failed else 'PARTIAL' if missed else 'VERIFIED'
            record = self.table(a['rows']) + '\nVerdict: ' + s['verdict']
            record += f"\n\n## Build and tests\nBuild: {a['build']}. Tests: {a['tests']}.\n{a['evidence']}\n"
            if 'release_proofs' in s:
                proof = s['release_proofs']
                record += '\n## Release proofs\n' + ', '.join(proof['names']) + ': reviews/' + proof['file'] + '\n'
            record += '\n## Mutation evidence\n' + '\n'.join(s.get('mutations', []))
            record += '\n\n## Review history\n' + '\n'.join(s['history'])
            record += '\n\n## Decisions\n' + '\n'.join(s['decisions']) + '\n'
            write(self.done, record)
            s['done_hash'] = file_hash(self.done)
            s['phase'] = 'DONE'
        else:
            s['phase'] = 'FINISHED'
            s['result'] = s['verdict']

    def run(self, batch=None):
        budget = Budget(batch)
        while True:
            self.verify()
            s = self.s
            if s.get('pending') or s.get('blocked'):
                return self.next_action()
            if s['phase'] == 'FINISHED':
                require(not changed(s['approved'], snap('take')), 'work changed after closure')
                return s['result']
            if not s.get('active'):
                wait = self.prepare()
                if wait:
                    return wait
            phase = s['phase']
            automatic = batch is None and phase == 'PLAN' and s['size'] in ('M', 'L')
            before = s['count']
            result = self.run_round(Budget(max(4, s['jobs'])) if automatic else budget)
            if automatic and s.get('active'):
                require(s['count'] > before, 'planning checkpoint made no progress')
                print(f'{s["active"]["stem"]}: checkpoint saved ({s["count"]} reviewer runs total)', flush=True)
                continue
            if result:
                return result
            if phase != s['phase'] and s['phase'] in ('PLAN', 'RED', 'BUILD'):
                return self.next_action()


def start(specs, args):
    require(re.fullmatch('[a-z0-9][a-z0-9-]*', args.slug), 'use a lower-case slug')
    require(args.jobs > 0 and args.max_rounds >= 0 and (args.clean is None or args.clean > 0), 'invalid limits')
    names = [p for p in specs.glob('[0-9][0-9][0-9]-*') if p.is_dir()]
    number = max([int(p.name[:3]) for p in names] + [0]) + 1
    require(number < 1000, 'no free three-digit number')
    folder = specs / f'{number:03d}-{args.slug}'
    prior = None
    for path in sorted(names, reverse=True):
        if subprocess.run(['git', 'show-ref', '--verify', '--quiet', control_name(path)]).returncode == 0:
            old = read_state(path)
            if any(g[0] == '0-rules' for g in old['gates']):
                prior = old['project']
                break
    profile = specs / 'project.json'
    current = file_hash(profile) if prior or profile.exists() else None
    adopt = not prior and current is not None
    replace = bool(prior and current != prior)
    (folder / 'reviews').mkdir(parents=True)
    state = {'request': text(args.request), 'phase': 'RULES', 'size': args.size, 'jobs': args.jobs, 'decide': args.decide, 'kit': fingerprint(),
           'transport': 'native' if os.environ.get('SPEC_GATES_NATIVE_QUEUE') else 'headless',
           'plan_clean': args.clean or 2, 'other_clean': args.clean or 1, 'limit': args.max_rounds, 'max_rounds': args.max_rounds,
           'round': 1, 'clean': 0, 'fix_rounds': 0, 'history': [], 'decisions': [], 'gates': [], 'tasks': [], 'sealed': {}}
    if current:
        state['project'] = current
    if prior:
        state['prior_rules'] = prior
    change = Change(folder, state)
    write(change.status, '# ' + folder.name + '\n')
    snapshot = snap('take')
    state.update(start=snapshot, approved=snapshot)
    ready = change.records / '0-ready-brief.md'
    subprocess.run([sys.executable, HERE / 'brief.py', '--ready', ready], check=True)
    subprocess.run([HERE / 'goldfish.sh', '--no-setup', ready, change.records / '0-ready-report.md', snapshot], check=True)
    row = change.seal()['0-ready-report.md']
    state['reviewer'] = [row[k] for k in ('cmd_sha256', 'settings_sha256', 'env_sha256')]
    if adopt:
        return f'{folder.name}: ' + change.question('Trust the existing project profile and run its commands', 'adopt-policy', snapshot)
    if replace:
        return f'{folder.name}: ' + change.question('Approve replacing the previously reviewed project policy and rerunning rules', 'replace-policy', snapshot)
    change.save()
    return f'{folder.name}: ready; inspect project rules and supply {specs}/project.json, then run {folder.name}'


def main():
    parser = argparse.ArgumentParser(description='Local spec-gates state machine')
    commands = parser.add_subparsers(dest='command', required=True)
    init = commands.add_parser('init')
    init.add_argument('slug')
    init.add_argument('--request', required=True)
    init.add_argument('--decide', choices=['mixed', 'user', 'auto'], default='mixed')
    init.add_argument('--size', choices=('S', 'M', 'L'), default='S')
    init.add_argument('--jobs', type=int, default=4)
    init.add_argument('--clean', type=int)
    init.add_argument('--max-rounds', type=int, default=2)
    for name in ('run', 'status', 'approve', 'verify'):
        cmd = commands.add_parser(name)
        cmd.add_argument('change')
        if name == 'run':
            cmd.add_argument('--batch', type=int, help='maximum fresh reviewer launches in this call')
        if name == 'approve':
            cmd.add_argument('--for', dest='decision', required=True)
            cmd.add_argument('--answer', required=True)
    args = parser.parse_args()
    require(Path(call('git', 'rev-parse', '--show-toplevel')).resolve() == Path.cwd(), 'run from the repository root')
    specs = Path(relative(os.environ.get('SPEC_DIR', 'specs').rstrip('/')))
    require(specs.resolve() == Path.cwd() / specs, 'linked specs folder')
    with (Path(call('git', 'rev-parse', '--absolute-git-dir')) / 'spec-gates.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.command == 'init':
            print(start(specs, args))
            return
        require(re.fullmatch(r'\d{3}-[a-z0-9-]+', args.change), 'use the change name only')
        folder = specs / args.change
        require((folder / 'reviews').resolve() == Path.cwd() / folder / 'reviews', 'linked records')
        change = Change(folder, read_state(folder))
        change.verify()
        if args.command in ('approve', 'run'):
            transport = 'native' if os.environ.get('SPEC_GATES_NATIVE_QUEUE') else 'headless'
            require(change.s['transport'] == transport, 'review transport changed; use the original session driver')
        if args.command == 'approve':
            print(change.approve(args))
        elif args.command == 'status':
            print(change.status_text(), change.next_action())
        elif args.command == 'verify':
            require(change.s['phase'] == 'FINISHED', 'no reviewed final verdict')
            verdict = change.run()
            print(verdict)
            if verdict != 'VERIFIED':
                sys.exit(1)
        else:
            require(args.batch is None or args.batch > 0, 'batch must be a positive launch limit')
            print(change.run(args.batch))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        sys.exit(f'engine: {exc}')
