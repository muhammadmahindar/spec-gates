import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import suppress
from pathlib import Path

from jobs import PROJECTS
from processes import run_group


PROFILES = {'standard': 2400, 'quality': 10800}
IDLE_SECONDS = 3900
SUBSCRIPTION = Path(__file__).resolve().parents[1] / 'scripts/subscription.py'
POLICY = '''Read CONTRIBUTING.md. Implement the request and add tests, preserving existing behavior. Use the current branch. No commits, pushes, installs, external services, real data or changes outside this disposable project. Temporary scratch copies are fine. Do not look at other projects, parent directories, session history or memory. Use only the existing tools. I decline new tools or dependencies, including mutation tools; if mutation testing is required, use manual mutation. If a decision requires my input, stop and state exactly what is needed. Do not simulate my answer. Finish if you can and give a short final status.'''


def require_subscription_kit(skill):
    for name in ('goldfish.sh', 'subscription.py'):
        path = skill / 'scripts' / name
        if not path.is_file() or path.read_bytes() != SUBSCRIPTION.with_name(name).read_bytes():
            sys.exit('Live comparisons require the current subscription launcher in both kits. No prompts sent.')


def copy_kit(skill, kit):
    kit.mkdir()
    for name in ('scripts', 'references'):
        shutil.copytree(skill / name, kit / name, ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copyfile(skill / 'SKILL.md', kit / 'SKILL.md')
    digest = hashlib.sha256()
    for path in sorted(kit.rglob('*')):
        if path.is_file():
            digest.update(path.relative_to(kit).as_posix().encode() + b'\0' + path.read_bytes() + b'\0')
    return digest.hexdigest()


def review_limit(size, profile):
    return 192 if profile == 'quality' else {'S': 40, 'M': 48, 'L': 72}[size]


def prepare(folder, task, skill, baseline_only=False, profile='standard', deadline=None):
    def git(*args):
        wait = 60 if deadline is None else min(60, deadline - time.monotonic())
        if wait <= 0:
            raise subprocess.TimeoutExpired(args, 0)
        result = run_group(['git', *args], cwd=repo, timeout=wait, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
        result.check_returncode()
        return result.stdout.decode('ascii').strip()

    if profile not in PROFILES:
        raise ValueError('Unknown trial profile')
    if baseline_only and (not skill or profile != 'standard'):
        raise ValueError('Use a skill and the standard profile for a baseline-only trial')
    cap = None
    folder.mkdir(mode=0o700, parents=True)
    repo = folder / 'repo'
    (folder / 'usage').mkdir()
    PROJECTS[task].seed(repo)
    git('init', '-q', '-b', 'trial')
    git('add', '.')
    prompt = PROJECTS[task].request + '\n\n' + POLICY
    if skill:
        shutil.copyfile(SUBSCRIPTION, folder / 'subscription.py')
        shutil.copyfile(Path(__file__).with_name('reviewer.py'), folder / 'observer')
        (folder / 'observer').chmod(0o700)
        kit = folder / 'kit'
        skill_hash = copy_kit(skill, kit)
        size = getattr(PROJECTS[task], 'size', 'S')
        cap = review_limit(size, profile)
        (folder / 'review-limit').write_text(str(cap), encoding='ascii')
        prompt += f'''\n\nUse spec-gates SIZE={size} DECIDE=auto MAX_PARALLEL=2. Read and follow the full skill at {kit}/SKILL.md, using its scripts and references there (read-only). This is an opt-in headless benchmark, not an interactive skill invocation. Use scripts/engine.py directly with the supplied GOLDFISH_CMD for the subscription-checked reviews. Do not start the interactive session.py bridge. Do not skip steps or decide on my behalf when the skill requires me to decide.'''
        if profile == 'quality':
            prompt += '\n\nUse the engine with CLEAN_ROUNDS=2 MAX_ROUNDS=2 (init --clean 2 --max-rounds 2). Stop at the first owner decision or STOP. Never restart a change to clear a finding or limit.'
    if baseline_only:
        prompt += '\n\nScope for this session: only run through step 0.4 (the first baseline). Stop there before the rules review and report the outcome, even if no decision is needed. Do not implement the feature yet.'
    (folder / 'request.txt').write_text(prompt + '\n', encoding='utf-8')
    tree = git('write-tree')
    if deadline is not None and time.monotonic() >= deadline:
        raise subprocess.TimeoutExpired('setup', 0)
    return {'seed_tree': tree, 'skill_sha256': skill_hash if skill else None,
            'observer_sha256': file_digest(folder / 'observer') if skill else None,
            'profile': profile, 'review_limit': cap, 'idle_limit': IDLE_SECONDS if profile == 'quality' else None}


def file_digest(path):
    try:
        if path.is_file() and not path.is_symlink():
            return hashlib.sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        pass
    return None


def review_slots(folder):
    return [p for p in (folder / 'usage').iterdir() if p.name.isascii() and p.name.isdecimal() and p.is_dir()]


class QualityWatch:
    def __init__(self, folder, size, deadline=None):
        self.folder = folder
        self.repo = folder / 'repo'
        self.size = size
        self.deadline = deadline
        self.next_check = 0
        self.last = 0
        self.seen = set()
        self.ref = None
        self.engine = {}

    def checkpoint(self):
        def git(*args):
            wait = 2 if self.deadline is None else min(2, self.deadline - time.monotonic())
            if wait <= 0:
                raise subprocess.TimeoutExpired(args, 0)
            return subprocess.check_output(['git', *args], cwd=self.repo, timeout=wait)

        refs = git('for-each-ref', '--format=%(objectname)', 'refs/spec-gates-engine/').splitlines()
        if not refs and not self.ref:
            return None
        ref, = refs
        if self.ref != ref:
            self.engine = json.loads(git('cat-file', 'blob', ref))
            self.ref = ref
        state = self.engine
        if not isinstance(state, dict) or type(state.get('count')) is not int or not isinstance(state.get('phase'), str):
            return 'invalid-checkpoint'
        if state.get('decisions'):
            return 'unauthorized-decision'
        if state.get('pending'):
            return 'owner-decision'
        if state.get('blocked'):
            return 'engine-stop'
        expected = dict(size=self.size, decide='auto', jobs=2, plan_clean=2, other_clean=2, max_rounds=2)
        if any(state.get(key) != value for key, value in expected.items()):
            return 'profile-mismatch'

    def verify_finish(self, inputs, deadline):
        with tempfile.TemporaryDirectory() as tmp:
            kit = Path(tmp) / 'kit'
            if copy_kit(self.folder / 'kit', kit) != inputs['skill_sha256']:
                return 'kit-changed'
            observer = inputs['observer_sha256']
            if file_digest(self.folder / 'observer') != observer or (self.engine.get('reviewer') or [None])[0] != observer:
                return 'verification-failed'
            count = self.engine.get('count')
            if not count or count != len(review_slots(self.folder)) or count > inputs['review_limit']:
                return 'verification-failed'
            if not all(self.engine.get(k) for k in ('gates', 'tasks', 'ledger', 'done_hash')):
                return 'verification-failed'
            status, = self.repo.glob('specs/*/status.md')
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return 'time-limit'
            command = [sys.executable, '-E', '-s', '-B', kit / 'scripts/engine.py', 'verify', status.parent.name]
            result = run_group(command, cwd=self.repo, timeout=min(remaining, 60), stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            (self.folder / 'verify.log').write_bytes(result.stdout)
            if result.returncode or result.stdout.strip() != b'VERIFIED':
                return 'verification-failed'

    def check(self, elapsed, state, finished=False):
        marks = set(state.items())
        poll = finished or elapsed >= self.next_check or elapsed - self.last >= IDLE_SECONDS
        if self.size and poll:
            self.next_check = elapsed + 2
            if (self.folder / 'review-limit-reached').exists():
                return 'review-limit'
            try:
                reason = self.checkpoint()
            except (ValueError, OSError, subprocess.SubprocessError, AttributeError):
                return 'invalid-checkpoint'
            if reason:
                return reason
            if finished:
                if self.engine.get('phase') != 'FINISHED':
                    return 'incomplete'
                if self.engine.get('result') != 'VERIFIED':
                    return 'not-verified'
            specs = self.repo / 'specs'
            if (specs / 'project.json').is_file():
                marks.add(('project', file_digest(specs / 'project.json')))
            for path in specs.glob('*/reviews/*.json'):
                if re.fullmatch(r'design\.json|T[1-9][0-9]*\.json', path.name) and path.is_file():
                    marks.add((path, file_digest(path)))
            for slot in review_slots(self.folder):
                marks.add((slot, 'started'))
                if (slot / 'usage.json').is_file():
                    marks.add((slot, 'finished'))
            if self.engine:
                marks.add((self.engine.get('phase'), self.engine.get('count')))
        if marks - self.seen:
            self.seen.update(marks)
            self.last = elapsed
        if elapsed - self.last >= IDLE_SECONDS:
            return 'stalled'


def stop_group(process):
    try:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGTERM)
            end = time.monotonic() + 10
            with suppress(subprocess.TimeoutExpired):
                process.wait(timeout=10)
            while time.monotonic() < end:
                with suppress(PermissionError):
                    os.killpg(process.pid, 0)
                time.sleep(0.05)
            os.killpg(process.pid, signal.SIGKILL)
    finally:
        process.wait(timeout=5)


def trial(folder, task, skill, limit=None, baseline_only=False, profile='standard'):
    if limit is None:
        limit = PROFILES[profile]
    if type(limit) is not int or limit <= 0 or profile == 'quality' and limit > PROFILES[profile]:
        raise ValueError('Use positive seconds, at most 10800 for quality')
    size = getattr(PROJECTS[task], 'size', 'S')
    started_at, started = time.time(), time.monotonic()
    deadline = started + limit if profile == 'quality' else None
    try:
        inputs = prepare(folder, task, skill, baseline_only, profile, deadline)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
        elapsed = time.monotonic() - started
        timeout = deadline is not None and elapsed >= limit
        reason = 'time-limit' if timeout else 'setup-failed'
        meta = {'task': task, 'size': size, 'skill': bool(skill), 'baseline_only': baseline_only,
                'profile': profile, 'limit': limit, 'idle_limit': IDLE_SECONDS if deadline else None,
                'review_limit': review_limit(size, profile) if skill else None, 'timeout': timeout,
                'stop_reason': reason, 'started_at': started_at, 'elapsed': round(elapsed, 2),
                'setup_failed': True, 'exit': None, 'events': []}
        (folder / 'trial.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
        sys.exit(f'Trial stopped during setup: {reason}. {exc}')
    repo = folder / 'repo'
    args = [sys.executable, '-I', SUBSCRIPTION, 'builder', '--scratch', str(folder)]
    env = {name: value for name, value in os.environ.items() if not name.startswith(('GOLDFISH_', 'GIT_')) and name != 'SPEC_DIR'}
    if skill:
        require_subscription_kit(folder / 'kit')
        args.extend(['--kit', str(folder / 'kit')])
        env['GOLDFISH_CMD'] = str(folder / 'observer')
        if profile == 'quality':
            env['SPEC_GATES_CANCEL_FILE'] = str((folder / 'closed').resolve())
    if deadline is None:
        started_at, started = time.time(), time.monotonic()
    if skill:
        (folder / 'deadline').write_text(str(started_at + limit), encoding='ascii')
    watch = QualityWatch(folder, size if skill else None, deadline) if profile == 'quality' else None
    previous = reason = None
    events = []
    with (folder / 'request.txt').open('rb') as stdin, (folder / 'response.json').open('wb') as output, (folder / 'stderr.log').open('wb') as errors:
        process = subprocess.Popen(args, cwd=repo, env=env, stdin=stdin, stdout=output, stderr=errors, start_new_session=True)
        try:
            while True:
                elapsed = time.monotonic() - started
                state = {name: file_digest(repo / name) for name in PROJECTS[task].paths}
                if previous != state:
                    events.append({'seconds': round(elapsed, 2), **state})
                    previous = state
                finished = process.poll() is not None
                if watch and elapsed < limit:
                    reason = watch.check(elapsed, state, finished)
                elapsed = time.monotonic() - started
                if elapsed >= limit:
                    reason = 'time-limit'
                if finished or reason:
                    break
                time.sleep(min(0.25, limit - elapsed))
        finally:
            cleanup_error = None
            if skill:
                (folder / 'closed').touch()
            if reason or process.poll() is None:
                try:
                    stop_group(process)
                except (OSError, subprocess.TimeoutExpired) as exc:
                    cleanup_error = str(exc)
    if process.returncode == 78 and reason in (None, 'incomplete'):
        reason = 'subscription-required'
    if not reason and process.returncode:
        reason = 'builder-exit'
    if not (reason or cleanup_error):
        try:
            result = json.loads((folder / 'response.json').read_text(encoding='utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError):
            result = None
        if not isinstance(result, dict) or not isinstance(result.get('result'), str):
            reason = 'invalid-response'
        elif result.get('is_error'):
            reason = 'builder-error'
    if watch and skill and not (reason or cleanup_error):
        try:
            reason = watch.verify_finish(inputs, started + limit)
        except (OSError, ValueError, TypeError, IndexError, KeyError, subprocess.SubprocessError):
            reason = 'verification-failed'
        elapsed = time.monotonic() - started
        if elapsed >= limit:
            reason = 'time-limit'
    meta = {**inputs, 'task': task, 'size': size, 'skill': bool(skill), 'baseline_only': baseline_only,
            'timeout': reason == 'time-limit', 'limit': limit, 'stop_reason': reason, 'cleanup_error': cleanup_error,
            'started_at': started_at, 'elapsed': round(elapsed, 2), 'exit': process.returncode, 'events': events}
    (folder / 'trial.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
    print(task, 'elapsed', meta['elapsed'], 'seconds, exit', process.returncode, 'reviewer calls', len(list((folder / 'usage').iterdir())))
    if cleanup_error:
        sys.exit(f'Check the trial process group: {cleanup_error}')
    if reason:
        sys.exit(f'Trial stopped: {reason}. Inspect local trial files.')
    print(result['result'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', required=True, type=Path, metavar='NEW_FOLDER')
    parser.add_argument('--task', required=True, choices=PROJECTS)
    parser.add_argument('--skill', type=Path)
    parser.add_argument('--profile', choices=PROFILES, default='standard')
    parser.add_argument('--seconds', type=int, help='wall deadline in seconds (default: standard 2400, quality 10800)')
    parser.add_argument('--baseline-only', action='store_true')
    options = parser.parse_args()
    if options.seconds is not None and (options.seconds <= 0 or options.profile == 'quality' and options.seconds > PROFILES['quality']):
        parser.error('Use positive seconds, at most 10800 for quality')
    if options.baseline_only and (not options.skill or options.profile != 'standard'):
        parser.error('Use --skill and the standard profile for a baseline-only trial')
    trial(options.live.resolve(), options.task, options.skill, options.seconds, options.baseline_only, options.profile)
