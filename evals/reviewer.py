#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def main():
    folder = Path(__file__).resolve().parent
    directory = folder / 'usage'
    deadline = float((folder / 'deadline').read_text(encoding='ascii'))
    if (folder / 'closed').exists() or time.time() >= deadline:
        sys.exit(124)
    args = sys.argv[1:]
    policy = folder / 'subscription.py'
    if args[-3:] == ['auth', 'status', '--json']:
        os.execv(sys.executable, [sys.executable, '-I', str(policy), 'status', '--scratch', str(folder)])
    cap = int((folder / 'review-limit').read_text(encoding='ascii')) if (folder / 'review-limit').is_file() else 40
    for index in range(cap):
        slot = directory / str(index)
        try:
            slot.mkdir()
            break
        except FileExistsError:
            continue
    else:
        (folder / 'review-limit-reached').touch()
        sys.exit(f'Trial limit of {cap} reviewer launches reached')
    if args[args.index('--output-format') + 1] != 'text':
        sys.exit('Expected a text reviewer')
    command = [sys.executable, '-I', policy, 'observe', '--scratch', slot]
    if '--model' in args:
        command += ['--model', args[args.index('--model') + 1]]
    start = time.monotonic()
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        while True:
            remaining = deadline - time.time()
            if remaining <= 0 or (folder / 'closed').exists():
                process.kill()
                sys.exit(124)
            try:
                response, _ = process.communicate(timeout=min(remaining, 1))
                break
            except subprocess.TimeoutExpired:
                continue
    if process.returncode:
        sys.exit(process.returncode)
    data = json.loads(response)
    meta = {key: data.get(key) for key in ('usage', 'modelUsage', 'num_turns', 'is_error', 'total_cost_usd')}
    meta['seconds'] = round(time.monotonic() - start, 2)
    (slot / 'usage.json').write_text(json.dumps(meta), encoding='utf-8')
    if data.get('is_error') or not isinstance(data.get('result'), str):
        sys.exit('No reviewer result')
    text = data['result']
    sys.stdout.buffer.write((text if text.endswith('\n') else text + '\n').encode('utf-8'))


if __name__ == '__main__':
    main()
