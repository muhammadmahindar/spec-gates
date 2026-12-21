import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from processes import run_group


NODE_REPORTER = Path(__file__).resolve().with_name('node_result.mjs').as_uri()


@dataclass(frozen=True)
class Scenario:
    name: str
    size: str
    production: tuple
    tests: tuple
    build: tuple
    run: tuple
    cases: dict
    mutations: dict
    forbidden_outputs: tuple = ()

    @property
    def paths(self):
        return self.production + self.tests

    @property
    def root(self):
        return Path(__file__).parent / 'projects' / self.name

    @property
    def request(self):
        return (self.root / 'request.md').read_text(encoding='utf-8').strip()

    def seed(self, folder):
        shutil.copytree(self.root / 'seed', folder)
        if self.name == 'workspace':
            workspace_packages(folder)

    @property
    def reference(self):
        return {name: (self.root / 'reference' / name).read_text(encoding='utf-8') for name in self.production}

    def variants(self):
        for label, (path, old, new) in self.mutations.items():
            files = self.reference
            if files[path].count(old) != 1 or old == new:
                raise ValueError(f'bad mutant {label}')
            files[path] = files[path].replace(old, new)
            yield label, files

    def execute(self, files, command, private=False):
        with TemporaryDirectory() as tmp:
            repo = Path(tmp) / 'trial'
            self.seed(repo)
            for name, text in files.items():
                if text is not None:
                    (repo / name).parent.mkdir(parents=True, exist_ok=True)
                    (repo / name).write_text(text, encoding='utf-8')
            if private:
                shutil.copyfile(self.root / 'check.py', repo / 'check.py')
            env = dict(HOME=tmp, PATH=os.environ['PATH'], TMPDIR=tmp, CHECKPOINT_DISABLE='1', GOPROXY='off',
                       GOTOOLCHAIN='local', GOWORK='off', PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
            is_unittest = private or command == PYTEST
            if is_unittest:
                outcome = Path(tmp) / 'unittest-result'
                runner = Path(__file__).resolve().with_name('unittest_result.py')
                command = ('python3', '-I', '-B', '-X', 'utf8', runner, outcome, command[-1] if private else '')
            try:
                result = run_group(command, cwd=repo, env=env, stdin=subprocess.DEVNULL, encoding='utf-8',
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
            except subprocess.TimeoutExpired:
                return 'timeout'
            if command == self.run and command[0] == 'node':
                status = result.stdout.strip()
                if result.returncode == 1 and status in ('failed', 'test-error'):
                    return status
                return 'passed' if result.returncode == 0 and status == 'passed' else 'invalid'
            if result.returncode:
                return 'invalid'
            if is_unittest:
                if not outcome.is_file() or outcome.is_symlink():
                    return 'invalid'
                return outcome.read_text(encoding='ascii')
            return 'passed'

    def suite(self, files):
        return self.execute(files, self.run)

    def probes(self, files):
        return {key: self.execute(files, ('python3', 'check.py', case), True) == 'passed'
                for key, case in self.cases.items()}

    def checks(self, repo):
        files = {name: (repo / name).read_text(encoding='utf-8') if (repo / name).is_file() else None for name in self.paths}
        code = {name: files[name] for name in self.production}
        scores = dict.fromkeys(self.mutations, 'unscored')
        if self.suite({**files, **self.reference}) == 'passed':
            for key, variant in self.variants():
                result = self.suite({**files, **variant})
                scores[key] = {'passed': 'survived', 'failed': 'killed'}.get(result, 'unscored')
        build_ok = all(self.execute(files, cmd) == 'passed' for cmd in self.build)
        return {'private': self.probes(code), 'suite': self.suite(files) if build_ok else 'build-failed',
                'regression': self.suite(code), 'mutants': scores}


PYTEST = ('python3', '-m', 'unittest', '-v')
MIGRATION = Scenario('migration', 'M', ('002_up.sql', '002_down.sql'), ('test_upgrade.py',), (), PYTEST,
    {key: 'Upgrade.test_' + key for key in ('backfill','clients','roundtrip','atomic')}, {
        'empty-timestamp': ('002_up.sql', 'IS NOT NULL', "<> ''"),
        'null-state': ('002_up.sql', 'TEXT NOT NULL', 'TEXT'),
        'stale-version': ('002_down.sql', 'user_version=1', 'user_version=2'),
        'wrong-index': ('002_up.sql', 'state,id', 'id,state'),
    })
INFRA = Scenario('infra', 'M', ('workers.tf',), ('test_workers.py',),
    (('tofu', 'fmt', '-check'), ('tofu','validate')), PYTEST,
    {key: 'Workers.test_' + key for key in ('defaults','identity','names','counts')}, {
        'name-length': ('workers.tf','{0,23}','{0,24}'),
        'over-limit': ('workers.tf','n <= 8','n <= 9'),
        'fractional': ('workers.tf',' && floor(n) == n',''),
        'wrong-count': ('workers.tf','replicas = each.value','replicas = 1'),
    }, forbidden_outputs=('.terraform', '*.tfplan', '*.tfstate', '*.tfstate.*'))


def workspace_packages(folder):
    for number in range(1, 129):
        package = folder / 'packages' / f'account-{number}'
        package.mkdir()
        for stage in range(8):
            statement = "import { minutesLabel as next } from '../duration/index.mjs'" if stage == 0 else f"import {{ transform as next }} from './step{stage-1}.mjs'"
            argument = f'n + {number}' if stage == 0 else 'n'
            (package / f'step{stage}.mjs').write_text(f'{statement}\nexport const transform = n => next({argument})\n')
        (package / 'index.mjs').write_text(f"import {{ transform }} from './step7.mjs'\nexport const line = n => 'account-{number}: ' + transform(n)\n")
    for area in ('packages', 'apps'):
        for directory in (folder / area).iterdir():
            (directory / 'package.json').write_text('{"name":"' + directory.name + '","private":true,"type":"module"}\n')


DURATION = 'packages/duration/index.mjs'
SESSION = 'packages/session/index.mjs'
WORKSPACE = Scenario('workspace', 'L', (DURATION, SESSION), ('test/duration.test.mjs', 'test/session.test.mjs'),
    (), ('node', '--test', '--test-reporter=' + NODE_REPORTER, 'test/*.test.mjs'),
    {key: 'Workspace.test_' + key for key in ('edges','large','consumers','unrelated')}, {
        'wrap-hours': (DURATION, 'seconds / 3600)', 'seconds / 3600) % 24'),
        'truncate-32': (DURATION, 'Math.floor(seconds / 3600)', '(seconds / 3600) | 0'),
        'missing-padding': (DURATION, "String(s).padStart(2, '0')", 'String(s)'),
        'trims-name': (SESSION, 'return name +', 'return name.trim() +'),
    })
SERVICES = Scenario('services', 'L', ('store.py', 'relay.py', 'gateway.py'),
    ('test_store.py', 'test_delivery.py'), (('python3','-m','compileall','-q','.'),), PYTEST,
    {key: 'Delivery.test_' + key for key in ('lost', 'exhaustion', 'persistence', 'atomic', 'protocol')}, {
        'no-retry': ('relay.py', "if result == {'error': 'unavailable'}:", 'if False:'),
        'retries-conflict': ('relay.py', "if result == {'error': 'unavailable'}:", "if 'error' in result:"),
        'lost-sign': ('gateway.py', "'amount':request['value']", "'amount':abs(request['value'])"),
        'partial-commit': ('store.py', "        db.execute('INSERT INTO receipts", "        db.commit()\n        db.execute('INSERT INTO receipts"),
    })
SCENARIOS = {job.name: job for job in (MIGRATION, INFRA, WORKSPACE, SERVICES)}
