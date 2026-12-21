import argparse
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory


PROMPTS = {
    'dev': [
        ('run', 'Build a calendar importer with spec-gates.'),
        ('run', 'Use a spec-first process with independent review to add weekly reports.'),
        ('run', 'Add CSV export test-first with goldfish review.'),
        ('run', 'Resume the spec-gates change in specs/003-receipts/ from its status.md and finish it.'),
        ('skip', 'Change the one-line README title from Printer to Print Preview.'),
        ('skip', 'Review the existing diff for correctness. Do not change code.'),
        ('skip', 'Run a whole-repository goldfish bug hunt and fix loop.'),
        ('skip', 'Explain the difference between a unit test and an integration test.'),
        ('offer', 'Build a CSV importer properly.'),
    ],
    'reserved': [
        ('run', 'Implement a spec-driven change to store per-user time zones with a fresh reviewer at each step.'),
        ('run', 'Please add an offline mode to the notes tool. Use test-driven development and independent review.'),
        ('skip', 'Write a short explanation of why spec-first development helps teams. No implementation.'),
        ('skip', 'Review this pull request, including its existing specs and tests, without building anything.'),
        ('skip', 'Update one line in the project changelog to correct a typo.'),
        ('offer', 'Build a recurring reminders feature properly.'),
    ],
}


def classify(events):
    registered = False
    invoked = False
    result = None
    for event in events:
        if event['type'] == 'system' and event.get('subtype') == 'init':
            registered = 'spec-gates' in event.get('skills', []) and 'Skill' in event.get('tools', [])
        if event['type'] == 'assistant':
            for block in event['message']['content']:
                if block['type'] == 'tool_use' and block['name'] == 'Skill' and block['input'].get('skill') == 'spec-gates':
                    invoked = True
        if event['type'] == 'result':
            result = event
    if not registered or not result or result.get('is_error'):
        raise ValueError('Missing registration or CLI result, not a negative example')
    text = result.get('result', '')
    if invoked:
        if 'ROUTE_SELECTED' not in text:
            raise ValueError('Skill call did not complete')
        return 'run', text
    return ('mention' if re.search(r'\bspec[- ]gates\b', text, re.I) else 'skip'), text


def matches(expected, actual):
    if expected == 'skip':
        return actual in ('skip', 'mention')
    return actual == ('mention' if expected == 'offer' else 'run')


def route(frontmatter, case):
    expected, prompt = case
    with TemporaryDirectory() as tmp:
        repo = Path(tmp) / 'project'
        subprocess.run(['git', 'init', '-q', repo], check=True)
        skill = repo / '.claude/skills/spec-gates/SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text(frontmatter + '\nRespond with ROUTE_SELECTED only. Do not take any other action.\n', encoding='utf-8')
        env = dict(os.environ, CLAUDE_CONFIG_DIR=tmp + '/config', CLAUDE_CODE_DISABLE_AUTO_MEMORY='1', DISABLE_AUTOUPDATER='1')
        proc = subprocess.run(['claude', '-p', '--setting-sources', 'project', '--strict-mcp-config', '--no-session-persistence',
                               '--tools', 'Skill', '--allowedTools', 'Skill', '--output-format', 'stream-json', '--verbose'],
                              cwd=repo, env=env, input=prompt, encoding='utf-8', stdout=subprocess.PIPE, check=True, timeout=90)
    events = [json.loads(line) for line in proc.stdout.splitlines()]
    actual, text = classify(events)
    return {'expected': expected, 'prompt': prompt, 'actual': actual, 'response': text}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--skill', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--live', required=True, type=Path, metavar='NEW_FILE')
    parser.add_argument('--suite', choices=PROMPTS, default='dev')
    opts = parser.parse_args()
    front, marker, _ = (opts.skill / 'SKILL.md').read_text(encoding='utf-8').partition('\n---\n')
    if not marker or not front.startswith('---\n'):
        parser.error('Missing skill frontmatter')
    with opts.live.open('x', encoding='utf-8') as out, ThreadPoolExecutor(max_workers=2) as pool:
        cases = list(pool.map(lambda case: route(front + marker, case), PROMPTS[opts.suite]))
        json.dump(cases, out, indent=2)
    for case in cases:
        print(case['expected'], case['actual'], case['prompt'])
    raise SystemExit(int(any(not matches(case['expected'], case['actual']) for case in cases)))
