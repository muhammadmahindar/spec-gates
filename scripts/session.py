import fcntl
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path


HERE = Path(__file__).resolve().parent
QUEUE = 'SPEC_GATES_NATIVE_QUEUE'
ROUTES = ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL', 'ANTHROPIC_PROFILE',
          'ANTHROPIC_FEDERATION_RULE_ID', 'CLAUDE_CODE_USE_BEDROCK', 'CLAUDE_CODE_USE_ANTHROPIC_AWS',
          'CLAUDE_CODE_USE_VERTEX', 'CLAUDE_CODE_USE_FOUNDRY')


def publish(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent) as f:
        f.write(data)
        f.flush()
        os.link(f.name, path)


def inbox():
    directory = subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], text=True, timeout=10).strip()
    return Path(directory) / 'spec-gates-session'


def live(queue):
    try:
        with (queue / 'running').open('rb') as f:
            fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except FileNotFoundError:
        pass
    return False


def host():
    return hashlib.sha256(os.fsencode(os.environ.get('CLAUDE_PID', ''))).hexdigest()


def active():
    control = inbox()
    if not control.is_file() or control.is_symlink():
        return None
    name, _, owner = control.read_text(encoding='ascii').partition('\n')
    if owner != host() or not re.fullmatch('sg-session-[a-z0-9_]+', name):
        return None
    queue = control.parent / name
    return queue if live(queue) else None


def dispatch():
    queue = active()
    if not queue:
        return {'state': 'IDLE'}
    jobs = []
    end = time.monotonic() + 5
    while queue.is_dir() and time.monotonic() < end:
        for item in sorted(queue.glob('*.json')):
            try:
                job = json.loads(item.read_bytes())
                os.rename(item, item.with_suffix('.sent'))
            except FileNotFoundError:
                continue
            jobs.append(job)
        if jobs:
            return {'state': 'REVIEW', 'jobs': jobs}
        time.sleep(0.1)
    return {'state': 'WAIT' if queue.is_dir() else 'IDLE'}


def prompt(repo, brief, ticket):
    submit = shlex.join([sys.executable, '-I', str(repo.parent / 'session.py'), 'reply', str(ticket)])
    return (f'Independent reviewer. Work only in the disposable Git copy {repo}. '
            f'Read the single assignment at {brief}. Follow its exact response format. '
            'Use only the supplied brief and evidence, not unrelated session context, prior opinions or memory. '
            'Do not delegate, use the network or work in the original checkout. '
            f'Run every project command from {shlex.quote(str(repo))}. '
            'Submit the full answer required by the brief, including END OF REVIEW, via Bash, not in chat. '
            'Replace the placeholder in this quoted here-document with your answer:\n'
            f"{submit} <<'END_SPEC_GATES_REPLY'\n<your complete answer>\nEND_SPEC_GATES_REPLY\n"
            'After a successful submission, reply only SUBMITTED. If you cannot submit, reply BLOCKED.')


def request(queue):
    repo = Path.cwd()
    brief = repo.parent / 'brief.md'
    assignment = sys.stdin.buffer.read()
    if not assignment or assignment != brief.read_bytes() or repo.name != 'repo':
        raise ValueError('missing or changed review assignment')
    key = uuid.uuid4().hex
    ticket = repo.parent / (key + '.job')
    response = ticket.with_suffix('.reply')
    record = queue / (key + '.json')
    job = dict(id=key, repo=str(repo), brief=str(brief), ticket=str(ticket), prompt=prompt(repo, brief, ticket))
    if not live(queue) or (queue / 'abort').exists():
        return 79
    publish(repo.parent / 'session.py', Path(__file__).read_bytes())
    publish(ticket, hashlib.sha256(assignment).hexdigest().encode())
    publish(record, json.dumps(job).encode())
    try:
        while live(queue) and not (queue / 'abort').exists():
            if record.with_suffix('.sent').exists() and response.is_file() and not response.is_symlink():
                sys.stdout.buffer.write(response.read_bytes())
                return 0
            time.sleep(0.1)
        return 79
    finally:
        for path in (record, record.with_suffix('.sent'), ticket):
            path.unlink(missing_ok=True)


def reply(ticket):
    if not re.fullmatch(r'[0-9a-f]{32}\.job', ticket.name) or ticket.parent != HERE or ticket.is_symlink():
        raise ValueError('invalid assignment')
    data = sys.stdin.buffer.read()
    if not data.strip():
        raise ValueError('empty answer')
    brief = ticket.parent / 'brief.md'
    if not ticket.is_file() or ticket.read_text(encoding='ascii') != hashlib.sha256(brief.read_bytes()).hexdigest():
        raise ValueError('expired or changed assignment')
    publish(ticket.with_suffix('.reply'), data)
    print('SUBMITTED')


def run(args):
    mode = args[0]
    if mode in ('init', 'run', 'approve', 'status', 'verify'):
        command = [sys.executable, '-E', '-s', '-B', HERE / 'engine.py', *args]
    elif mode == 'combined':
        command = [sys.executable, '-E', '-s', '-B', HERE / 'combined.py', *args[1:]]
    elif mode == 'goldfish':
        command = [HERE / 'goldfish.sh', *args[1:]]
    else:
        raise ValueError('expected init, run, approve, status, verify, next, abort, combined or goldfish')
    if mode not in ('status', 'verify') and any(os.environ.get(k) for k in ROUTES):
        raise ValueError('Claude subscription session required; explicit API or provider routing detected. No review started.')
    control = inbox()
    fd = os.open(control, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+', encoding='ascii') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('a session command is already active; use next') from None
        with tempfile.TemporaryDirectory(prefix='sg-session-', dir=control.parent) as tmp, (Path(tmp) / 'running').open('xb') as owner:
            fcntl.flock(owner, fcntl.LOCK_EX)
            lock.truncate(0)
            lock.write(Path(tmp).name + '\n' + host())
            lock.flush()
            env = {k: v for k, v in os.environ.items() if not k.startswith('GOLDFISH_')}
            env[QUEUE] = tmp
            env['SPEC_GATES_CANCEL_FILE'] = str(Path(tmp) / 'abort')
            return subprocess.run(command, env=env).returncode


def main(args):
    if args == ['next']:
        print(json.dumps(dispatch()))
    elif args == ['abort']:
        queue = active()
        if queue:
            (queue / 'abort').touch()
    elif len(args) == 2 and args[0] == 'reply':
        reply(Path(args[1]))
    elif len(args) == 2 and args[0] == 'request':
        return request(Path(args[1]))
    else:
        return run(args)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, OSError, subprocess.SubprocessError, IndexError) as exc:
        sys.exit(f'spec-gates session: {exc}')
