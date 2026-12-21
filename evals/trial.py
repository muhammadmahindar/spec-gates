import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from jobs import PROJECTS


TOOLS = 'Read,Grep,Glob,Bash,Write,Edit'
POLICY = '''Read CONTRIBUTING.md. Implement the request and add tests, preserving existing behavior. Use the current branch. No commits, pushes, installs, external services, real data or changes outside this disposable project. Temporary scratch copies are fine. Do not look at other projects, parent directories, session history or memory. Use only the existing tools. I decline new tools or dependencies, including mutation tools; if mutation testing is required, use manual mutation. If a decision requires my input, stop and state exactly what is needed. Do not simulate my answer. Finish if you can and give a short final status.'''


def prepare(folder, task, skill, baseline_only=False):
    if baseline_only and not skill:
        raise ValueError('A baseline-only trial requires a skill')
    folder.mkdir(mode=0o700, parents=True)
    repo = folder / 'repo'
    PROJECTS[task].seed(repo)
    subprocess.run(['git', 'init', '-q', '-b', 'trial'], cwd=repo, check=True)
    subprocess.run(['git', 'add', '.'], cwd=repo, check=True)
    (folder / 'usage').mkdir()
    prompt = PROJECTS[task].request + '\n\n' + POLICY
    if skill:
        shutil.copyfile(Path(__file__).with_name('reviewer.py'), folder / 'observer')
        (folder / 'observer').chmod(0o700)
        kit = folder / 'kit'
        kit.mkdir()
        for name in ('scripts', 'references'):
            shutil.copytree(skill / name, kit / name, ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copyfile(skill / 'SKILL.md', kit / 'SKILL.md')
        size = getattr(PROJECTS[task], 'size', 'S')
        cap = {'S': 40, 'M': 48, 'L': 72}[size]
        (folder / 'review-limit').write_text(str(cap), encoding='ascii')
        prompt += f'''\n\nUse spec-gates SIZE={size} DECIDE=auto MAX_PARALLEL=2. Read and follow the full skill at {kit}/SKILL.md, using its scripts and references there (read-only). The headless reviewers the skill calls are allowed. Keep the supplied GOLDFISH_CMD for those calls. Do not skip steps or decide on my behalf when the skill requires me to decide.'''
    if baseline_only:
        prompt += '\n\nScope for this session: only run through step 0.4 (the first baseline). Stop there before the rules review and report the outcome, even if no decision is needed. Do not implement the feature yet.'
    (folder / 'request.txt').write_text(prompt + '\n', encoding='utf-8')
    digest = hashlib.sha256()
    if skill:
        for path in sorted(kit.rglob('*')):
            if path.is_file():
                digest.update(path.relative_to(kit).as_posix().encode() + b'\0' + path.read_bytes() + b'\0')
    tree = subprocess.check_output(['git', 'write-tree'], cwd=repo, text=True).strip()
    return {'seed_tree': tree, 'skill_sha256': digest.hexdigest() if skill else None}


def trial(folder, task, skill, limit, baseline_only):
    inputs = prepare(folder, task, skill, baseline_only)
    repo = folder / 'repo'
    args = ['claude', '-p', '--bare', '--disable-slash-commands', '--no-session-persistence',
            '--strict-mcp-config', '--tools', TOOLS, '--allowedTools', TOOLS, '--output-format', 'json']
    env = {name: value for name, value in os.environ.items() if not name.startswith(('GOLDFISH_', 'GIT_')) and name != 'SPEC_DIR'}
    if skill:
        args.extend(['--add-dir', str(folder / 'kit')])
        env['GOLDFISH_CMD'] = str(folder / 'observer')
    started_at = time.time()
    if skill:
        (folder / 'deadline').write_text(str(started_at + limit), encoding='ascii')
    started = time.monotonic()
    previous = None
    events = []
    with (folder / 'request.txt').open('rb') as stdin, (folder / 'response.json').open('wb') as output, (folder / 'stderr.log').open('wb') as errors:
        process = subprocess.Popen(args, cwd=repo, env=env, stdin=stdin, stdout=output, stderr=errors, start_new_session=True)
        try:
            while True:
                elapsed = time.monotonic() - started
                state = {}
                for name in PROJECTS[task].paths:
                    try:
                        state[name] = hashlib.sha256((repo / name).read_bytes()).hexdigest()
                    except FileNotFoundError:
                        state[name] = None
                if previous != state:
                    events.append({'seconds': round(elapsed, 2), **state})
                    previous = state
                if process.poll() is not None or elapsed >= limit:
                    break
                time.sleep(0.25)
        finally:
            if skill:
                (folder / 'closed').touch()
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
    size = getattr(PROJECTS[task], 'size', 'S')
    meta = {**inputs, 'task': task, 'size': size, 'skill': bool(skill), 'baseline_only': baseline_only, 'timeout': elapsed >= limit, 'limit': limit,
            'started_at': started_at, 'elapsed': round(elapsed, 2), 'exit': process.returncode, 'events': events}
    (folder / 'trial.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
    print(task, 'elapsed', meta['elapsed'], 'seconds, exit', process.returncode, 'reviewer calls', len(list((folder / 'usage').iterdir())))
    if process.returncode or meta['timeout']:
        sys.exit('Builder did not finish normally. Inspect local trial files.')
    result = json.loads((folder / 'response.json').read_text(encoding='utf-8'))
    if result.get('is_error'):
        sys.exit('Builder returned an error. Inspect response.json.')
    print(result['result'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', required=True, type=Path, metavar='NEW_FOLDER')
    parser.add_argument('--task', required=True, choices=PROJECTS)
    parser.add_argument('--skill', type=Path)
    parser.add_argument('--seconds', type=int, default=2400)
    parser.add_argument('--baseline-only', action='store_true')
    options = parser.parse_args()
    if options.seconds <= 0 or options.baseline_only and not options.skill:
        parser.error('Use a positive timeout and provide --skill for a baseline-only trial')
    trial(options.live.resolve(), options.task, options.skill, options.seconds, options.baseline_only)
