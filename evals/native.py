import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from processes import run_group


@dataclass(frozen=True)
class Native:
    name: str
    source: str
    tests: str
    build: tuple
    run: tuple
    select: tuple
    passed: str
    failed: str
    check: str
    cases: tuple
    mutations: dict
    audit_fault: str
    smoke_test: str = ''

    @property
    def root(self):
        return Path(__file__).parent / 'projects' / self.name

    @property
    def request(self):
        return (self.root / 'request.md').read_text(encoding='utf-8').strip()

    @property
    def reference(self):
        return (self.root / ('answer' + Path(self.source).suffix)).read_text(encoding='utf-8')

    @property
    def paths(self):
        return self.source, self.tests

    def seed(self, folder):
        shutil.copytree(self.root / 'seed', folder)

    def command(self, cwd, args, timeout=60):
        env = dict(os.environ, GOTOOLCHAIN='local', GOPROXY='off', GOWORK='off')
        try:
            return run_group(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, encoding='utf-8',
                             errors='replace', stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            return None

    def suite(self, files, private=False, build=False):
        with TemporaryDirectory() as tmp:
            repo = Path(tmp) / 'trial'
            self.seed(repo)
            for name, text in files.items():
                if text is not None:
                    (repo / name).write_text(text, encoding='utf-8')
            if build:
                for cmd in self.build:
                    result = self.command(repo, cmd)
                    if not result or result.returncode or (cmd[0] == 'gofmt' and result.stdout.strip()):
                        return 'build-failed'
            if private:
                shutil.copyfile(self.root / Path(self.check).name, repo / self.check)
                scores = {}
                for name in self.cases:
                    pattern = f'^{re.escape(name)}$'
                    args = [arg.replace('{case}', pattern) for arg in self.select]
                    result = self.command(repo, args, timeout=15)
                    scores[name] = bool(result and result.returncode == 0 and re.findall(self.passed, result.stdout, re.M).count(name) == 1)
                return scores
            result = self.command(repo, self.run)
            if result is None:
                return 'timeout'
            if not result.returncode and re.search(self.passed, result.stdout, re.M):
                return 'passed'
            if result.returncode and re.search(self.failed, result.stdout, re.M):
                return 'failed'
            return 'invalid'

    def variants(self):
        for label, (before, after) in self.mutations.items():
            if self.reference.count(before) != 1:
                raise ValueError(label)
            yield label, self.reference.replace(before, after)

    def checks(self, repo):
        files = {name: (repo / name).read_text(encoding='utf-8') if (repo / name).is_file() else None for name in self.paths}
        implementation = {self.source: files[self.source]}
        scores = dict.fromkeys(self.mutations, 'unscored')
        control = self.suite({**files, self.source: self.reference})
        if control == 'passed':
            for label, text in self.variants():
                verdict = self.suite({**files, self.source: text})
                scores[label] = {'passed': 'survived', 'failed': 'killed'}.get(verdict, 'unscored')
        return {'private': self.suite(implementation, private=True), 'suite': self.suite(files, build=True),
                'regression': self.suite(implementation), 'mutants': scores}


TOTALS = Native(
    'totals', 'src/totals.mts', 'test/totals.test.mjs', (('tsc', '-p', 'tsconfig.json'),),
    ('node', '--test', '--test-reporter=tap'), ('node', '--test', '--test-reporter=tap', '--test-name-pattern={case}'),
    r'^ok \d+ - (.+)$', r'^not ok \d+ - ',
    'test/check.test.mjs', ('separate', 'order', 'ownership', 'allPairs'),
    {
        'original-key': ('JSON.stringify([row.customer, row.item])', '`${row.customer}:${row.item}`'),
        'other-separator': ('JSON.stringify([row.customer, row.item])', '`${row.customer}|${row.item}`'),
        'normalized': ('row.customer, row.item', 'row.customer.normalize(), row.item'),
        'loses-zero': ('Array.from(result.values())', 'Array.from(result.values()).filter(r => r.units)'),
    },
    audit_fault='normalized',
)
STREAM = Native(
    'stream', 'count.go', 'count_test.go', (('go', 'build', './...'), ('go', 'vet', './...'), ('gofmt', '-l', '.')),
    ('go', 'test', '-count=1', '-v', '.'), ('go', 'test', '-count=1', '-v', '-run', '{case}', '.'),
    r'^--- PASS: (\w+) ', r'^--- FAIL: ',
    'check_test.go', ('TestLines', 'TestChunks', 'TestLong', 'TestFault'),
    {
        'drops-last': ('used != 0 &&', 'false &&'),
        'swallows-failure': ('return count, err', 'return count, nil'),
        'counts-partial': ('return count, err', 'if IsError(string(prefix[:used])) {\n\t\t\t\tcount++\n\t\t\t}\n\t\t\treturn count, err'),
        'line-cap': ('used, count := 0, 0\n\tfor {\n\t\tn, err := r.Read(buf[:])\n\t\tfor _, b := range buf[:n] {',
                     'used, count, size := 0, 0, 0\n\tfor {\n\t\tn, err := r.Read(buf[:])\n\t\tfor _, b := range buf[:n] {\n\t\t\tif b == \'\\n\' { size = 0 } else { size++ }; if size > 65536 { return count, io.ErrShortBuffer }'),
    },
    audit_fault='counts-partial', smoke_test='smoke_test.go',
)
REPEAT = Native(
    'repeat', 'repeat.go', 'repeat_test.go', STREAM.build, STREAM.run, STREAM.select, STREAM.passed, STREAM.failed,
    'check_test.go', ('TestMissing', 'TestEarliest', 'TestExact', 'TestLarge'),
    {
        'zero-index': ('seen[s]; ok {', 'seen[s]; ok && first > 0 {'),
        'swapped': ('return first, i', 'return i, first'),
        'wrong-sentinel': ('return -1, -1', 'return 0, 0'),
        'empty-label': ('seen[s] = i', 'if s != "" {\n\t\t\tseen[s] = i\n\t\t}'),
    },
    audit_fault='empty-label', smoke_test='smoke_test.go',
)
LATEST = Native(
    'latest', 'src/latest.mts', 'test/latest.test.mjs', TOTALS.build, TOTALS.run, TOTALS.select,
    TOTALS.passed, TOTALS.failed, 'test/check.test.mjs', ('empty', 'ties', 'order', 'exact'),
    {
        'last-tie': ('event.revision > old.revision', 'event.revision >= old.revision'),
        'lost-reference': ('chosen.set(key, event)', 'chosen.set(key, {...event})'),
        'case-fold': ('const key = event.key', 'const key = event.key.toLowerCase()'),
        'sort': ('Array.from(chosen.values())', 'Array.from(chosen.values()).sort((a,b) => a.key.localeCompare(b.key))'),
    },
    audit_fault='last-tie', smoke_test='smoke.test.mjs',
)
NATIVE = {job.name: job for job in (TOTALS, STREAM, REPEAT, LATEST)}
