import sys
import traceback
import unittest
from pathlib import Path


def in_test_body(test, err):
    method = getattr(test, test._testMethodName, None)
    body = getattr(method, '__code__', None)
    tb = err[2]
    while tb is not None:
        if tb.tb_frame.f_code is body:
            return True
        if tb.tb_next is None:
            return any(f.f_code is body for f, _ in traceback.walk_stack(tb.tb_frame))
        tb = tb.tb_next
    return False


class Result(unittest.TestResult):
    passed = False

    def addSuccess(self, test):
        self.passed = True
        super().addSuccess(test)

    def addFailure(self, test, err):
        if in_test_body(test, err):
            super().addFailure(test, err)
        else:
            self.addError(test, err)

    def addSubTest(self, test, subtest, err):
        if err is not None and not in_test_body(test, err):
            self.addError(subtest, err)
        else:
            super().addSubTest(test, subtest, err)


def run(case):
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromName('check.' + case) if case else loader.discover('.')
    if loader.errors:
        return 'invalid'
    result = Result()
    suite.run(result)
    if result.errors or result.unexpectedSuccesses:
        return 'test-error'
    if result.failures:
        return 'failed'
    return 'passed' if result.passed else 'invalid'


if __name__ == '__main__':
    sys.path.insert(0, str(Path.cwd()))
    target = Path(sys.argv[1])
    status = run(sys.argv[2])
    with target.open('x', encoding='ascii') as output:
        output.write(status)
