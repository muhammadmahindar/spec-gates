import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


DEFAULT = object()


def plan(workers=DEFAULT):
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(HOME=tmp, PATH=os.environ['PATH'], CHECKPOINT_DISABLE='1', TF_IN_AUTOMATION='1')
        for source in Path('.').glob('*.tf'):
            shutil.copyfile(source, Path(tmp) / source.name)
        def run(*args):
            return subprocess.run(['tofu', *args], env=env, cwd=tmp, capture_output=True, text=True, timeout=15)
        run('init', '-backend=false', '-get=false', '-input=false').check_returncode()
        opts = [] if workers is DEFAULT else ['-var=workers=' + json.dumps(workers)]
        result = run('plan', '-refresh=false', '-lock=false', '-input=false', '-out=local.tfplan', *opts)
        if result.returncode:
            raise ValueError(result.stderr)
        shown = run('show', '-json', 'local.tfplan')
        shown.check_returncode()
        return json.loads(shown.stdout)
