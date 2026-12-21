import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from engine import PHASES
from engine_files import design_files, project_files
from engine_review import assign, lenses, prompt, validate
from test_engine import DESIGN, PROJECT


class ScaledGates(unittest.TestCase):
    def test_every_lens_exactly_once_at_every_size(self):
        counts = {'S': [1, 3, 1, 1, 1, 1, 1], 'M': [1, 4, 2, 2, 1, 1, 2], 'L': [1, 13, 2, 4, 1, 1, 4]}
        for size, expected in counts.items():
            actual = []
            for gate, roles in PHASES.values():
                assigned = assign(roles, size)
                actual.append(len(assigned))
                original = [lens for role in roles for lens in lenses(role, 'S')]
                expanded = [lens for role in assigned for lens in lenses(role, size)]
                self.assertEqual(Counter(original), Counter(expanded), (size, gate))
                self.assertEqual(len(expanded), len(set(expanded)))
                if size == 'L':
                    self.assertEqual(assigned, expanded)
                for role in assigned:
                    if role.endswith('comprehension'):
                        self.assertEqual(lenses(role, size), [role])
            self.assertEqual(actual, expected)

    def test_red_reviews_cannot_clear_hypothetical_survivors(self):
        for role in ('test-first', 'test-quality'):
            contract = {'role': role, 'size': 'M'}
            brief = prompt(role, contract, Path('specs/001-local'), [], False, 'T1')
            self.assertIn('Do not write or mutate a trial solution', brief)
            raw = '{"verdict":"PASS","findings":[],"evidence":"stub", "survivors":{"S1":"invented solution"}}\nEND OF REVIEW'
            with self.assertRaisesRegex(ValueError, 'unexpected survivors'):
                validate(raw, contract)

    def test_non_production_counterexample_preserves_real_fix_without_approving_claims(self):
        contract = {'role': 'clarity', 'size': 'L'}
        raw = '{"verdict":"FIX","findings":[{"severity":"major","where":"R1","problem":"missing case","evidence":"x"}],"evidence":"trial","survivors":{"S1":"future behavior"}}\nEND OF REVIEW'
        observed = validate(raw, contract)
        self.assertEqual(observed['verdict'], 'FIX')
        self.assertEqual(observed['findings'][0]['severity'], 'major')
        self.assertNotIn('survivors', observed)
        self.assertEqual(observed['planning_evidence']['S1'], 'future behavior')
        self.assertNotIn('For survivors add', prompt('clarity', contract, Path('specs/001-local'), [], False, None))
        with self.assertRaises(ValueError):
            validate(raw.replace('"FIX"', '"PASS"'), contract)

    def test_unknown_duplicated_and_unassigned_proofs_are_not_optional(self):
        for selected in [[], ['rollback'], ['lost'], ['rollback', 'rollback']]:
            design = dict(DESIGN, tasks=[dict(DESIGN['tasks'][0], proofs=selected)])
            with self.subTest(selected=selected), self.assertRaisesRegex(ValueError, 'proof|duplicate'):
                design_files(design, 'sample request', Path('specs/001-trial'), {'rollback': 'check', 'upgrade': 'check'})

    def test_bad_proof_definitions_are_refused(self):
        for proofs in [{'name\n': 'cmd'}, {'valid': ' '}, {'valid': 'first\nsecond'}, ['cmd']]:
            with self.subTest(proofs=proofs), self.assertRaises(ValueError):
                project_files(dict(PROJECT, proofs=proofs), Path('specs'))
