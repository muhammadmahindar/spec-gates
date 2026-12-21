import fcntl
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


WRITER = Path(__file__).resolve().parents[1] / 'scripts' / 'ledger.py'


class Ledger(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='ledger race ')
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'goldfish-runs.tsv'

    def command(self, number):
        fields = [f'specs/change/reviews/{number}-report.md', 'ok', *['a' * 64] * 12]
        return [sys.executable, '-I', WRITER, self.path, *fields]

    def test_process_contention_keeps_every_row_and_the_entire_chain(self):
        def append(number):
            subprocess.run(self.command(number), check=True, timeout=20)
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(append, range(40)))
        header, *lines = self.path.read_bytes().splitlines(keepends=True)
        self.assertEqual(len(lines), 40)
        self.assertEqual(header.count(b'\t'), 15)
        digest = hashlib.sha256(header)
        observed = set()
        for line in lines:
            cells = line.rstrip(b'\n').split(b'\t')
            self.assertEqual(len(cells), 16)
            self.assertEqual(cells[-1], digest.hexdigest().encode())
            digest.update(line)
            observed.add(cells[1].decode())
        self.assertEqual(observed, {self.command(i)[4] for i in range(40)})

    def test_writer_waits_for_lock_and_reads_after_acquiring_it(self):
        subprocess.run(self.command(1), check=True)
        before = self.path.read_bytes()
        row = before.splitlines()[1].replace(b'1-report', b'owner-report').rsplit(b'\t', 1)[0]
        extra = row + b'\t' + hashlib.sha256(before).hexdigest().encode() + b'\n'
        with self.path.open('ab') as owner:
            fcntl.flock(owner, fcntl.LOCK_EX)
            with subprocess.Popen(self.command(2)) as child:
                try:
                    with self.assertRaises(subprocess.TimeoutExpired):
                        child.wait(timeout=0.4)
                    owner.write(extra)
                    owner.flush()
                finally:
                    fcntl.flock(owner, fcntl.LOCK_UN)
                self.assertEqual(child.wait(timeout=10), 0)
        actual = self.path.read_bytes()
        self.assertTrue(actual.startswith(before + extra))
        self.assertEqual(len(actual.splitlines()), 4)
        self.assertEqual(actual.splitlines()[-1].split(b'\t')[-1], hashlib.sha256(before + extra).hexdigest().encode())

    def test_linked_ledger_never_writes_to_the_target(self):
        target = self.path.with_name('other.tsv')
        target.touch()
        self.path.symlink_to(target)
        self.assertNotEqual(subprocess.run(self.command(1), capture_output=True).returncode, 0)
        self.assertEqual(target.read_bytes(), b'')

    def test_fifo_is_not_a_ledger(self):
        os.mkfifo(self.path)
        result = subprocess.run(self.command(1), capture_output=True, timeout=3)
        self.assertNotEqual(result.returncode, 0)

    def test_invalid_fields_or_partial_previous_row_never_extend_the_file(self):
        subprocess.run(self.command(1), check=True)
        before = self.path.read_bytes()
        args = self.command(2)
        args[4] = 'broken\tname'
        self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
        self.assertEqual(self.path.read_bytes(), before)
        with self.path.open('ab') as out:
            out.write(b'cut off')
        self.assertNotEqual(subprocess.run(self.command(3), capture_output=True).returncode, 0)
        self.assertEqual(self.path.read_bytes(), before + b'cut off')
