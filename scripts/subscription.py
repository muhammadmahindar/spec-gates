import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


DENIED = 78
PLANS = ('pro', 'max', 'ultra', 'team', 'enterprise')
SETTINGS = '{"forceLoginMethod":"claudeai","fastMode":false,"autoMemoryEnabled":false,"disableAllHooks":true}'


def environment(profiles):
    blocked = ('ANTHROPIC_', 'CLAUDE_', 'CLAUDECODE', 'AWS_', 'AZURE_', 'GOOGLE_', 'VERTEX_', 'CLOUD_ML_')
    env = {k: v for k, v in os.environ.items() if not k.startswith(blocked) or k == 'CLAUDE_CONFIG_DIR'}
    env.update(ANTHROPIC_CONFIG_DIR=str(profiles), DISABLE_AUTOUPDATER='1', CLAUDE_CODE_DISABLE_AUTO_MEMORY='1',
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1', CLAUDE_CODE_DISABLE_BACKGROUND_TASKS='1')
    return env


def eligible(status):
    if not (isinstance(status, dict) and status.get('loggedIn') is True and status.get('authMethod') == 'claude.ai'
            and status.get('apiProvider') == 'firstParty' and status.get('subscriptionType') in PLANS
            and not status.get('apiKeySource')):
        return False
    expires = status.get('loginExpiresAt')
    if expires is None:
        return True
    return isinstance(expires, str) and datetime.fromisoformat(expires.replace('Z', '+00:00')) > datetime.now(timezone.utc)


def check(command, env):
    try:
        result = subprocess.run([*command, 'auth', 'status', '--json'], stdin=subprocess.DEVNULL,
                                capture_output=True, env=env, timeout=15)
        status = json.loads(result.stdout) if result.returncode == 0 else None
        if eligible(status):
            return {k: status[k] for k in ('loggedIn', 'authMethod', 'apiProvider', 'subscriptionType')}
    except (OSError, ValueError, TypeError, subprocess.TimeoutExpired):
        return None


def main():
    parser = argparse.ArgumentParser(description='Require a saved Claude Code subscription before sending a prompt')
    parser.add_argument('role', choices=('check', 'review', 'builder', 'observe', 'routing', 'status'))
    parser.add_argument('--cli')
    parser.add_argument('--model')
    parser.add_argument('--kit')
    parser.add_argument('--scratch')
    args = parser.parse_args()
    if os.environ.get('GOLDFISH_SETTINGS'):
        sys.exit('Custom settings are not supported for subscription reviews.')
    default = os.environ.get('GOLDFISH_CMD') if args.role == 'check' else None
    cli = shutil.which(args.cli or default or 'claude')
    if not cli:
        print('Claude Code not found. Install it and sign in with a Claude subscription.', file=sys.stderr)
        return DENIED
    command = [os.path.abspath(cli)]
    if args.role == 'routing':
        command += ['--setting-sources', 'project']
    else:
        command += ['--safe-mode', '--restricted', '--setting-sources', '']
    command += ['--settings', SETTINGS, '--strict-mcp-config']
    if args.role != 'routing':
        command.append('--disable-slash-commands')
    with tempfile.TemporaryDirectory(dir=args.scratch) as profiles:
        env = environment(profiles)
        status = check(command, env)
        if not status:
            print('Claude subscription required. Sign in with /login using your Claude plan and check /status. '
                  'No API fallback or prompt sent.', file=sys.stderr)
            return DENIED
        if args.role == 'status':
            print(json.dumps(status))
            return 0
        if args.role == 'check':
            print('Claude subscription login confirmed. No prompt sent.')
            return 0
        tools = 'Read,Grep,Glob,Bash'
        if args.role == 'builder':
            tools += ',Write,Edit'
        if args.role == 'routing':
            tools = 'Skill'
        output = {'review': 'text', 'routing': 'stream-json'}.get(args.role, 'json')
        command += ['-p', '--no-session-persistence', '--tools', tools, '--allowedTools', tools, '--output-format', output]
        if args.role == 'routing':
            command.append('--verbose')
        if args.model:
            command += ['--model', args.model]
        if args.kit:
            command += ['--add-dir', str(Path(args.kit).resolve())]
        os.execve(command[0], command, env)


if __name__ == '__main__':
    sys.exit(main())
