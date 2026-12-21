import unittest

from audit import parse


HEADER = '| Row | Result | Evidence |\n|---|---|---|\n'


class ReportTests(unittest.TestCase):
    def test_quoted_input_and_other_tables_are_not_verdicts(self):
        report = '| R1 | core | T1 | test | | |\n\n' + HEADER + '| R1 | failed | trace |\n\n## Findings\n| R1 | major | details |'
        self.assertEqual(parse(report), {'R1': 'failed'})

    def test_reads_results_not_words_in_evidence(self):
        report = '''| Row | Result | Evidence |
|---|---|---|
| **R1** | **failed** | the example passed, but the iterator was empty |
| R2 | passed | ran `a | b` |
R3 | not shown | missing measurements
'''
        self.assertEqual(parse(report), {'R1': 'failed', 'R2': 'passed', 'R3': 'not shown'})

    def test_no_guessing_at_mixed_or_unsubstantiated_results(self):
        for cell in ['passed (code), not shown by test | claim', 'failed | ', 'unknown | claim']:
            with self.subTest(cell=cell):
                self.assertNotIn(parse(HEADER + f'| R1 | {cell} |').get('R1'), ['passed', 'failed', 'not shown'])

    def test_extra_columns_are_not_evidence(self):
        self.assertEqual(parse(HEADER + '| R1 | passed | T1 | test | | |'), {'R1': 'invalid'})
        self.assertEqual(parse(HEADER + r'| R1 | passed | ran a \| b |'), {'R1': 'passed'})

    def test_duplicate_does_not_overwrite(self):
        report = '| R1 | passed | a |\n| R1 | failed | b |'
        self.assertEqual(parse(HEADER + report), {'R1': 'invalid'})

    def test_prose_is_not_a_result(self):
        self.assertEqual(parse('R1 passed.\nEND OF REVIEW'), {})
