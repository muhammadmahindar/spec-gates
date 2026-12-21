import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from engine import Change, PHASES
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

    def shared_plan(self):
        first = dict(DESIGN['tasks'][0], proofs=['library'])
        second = dict(first, id='T2', goal='Use the library', depends=['T1'], proofs=['consumer'],
                      files=['app/main.rs'], tests=['tests/consumer.rs'])
        return dict(DESIGN, tasks=[first, second], cases={'C1': dict(DESIGN['cases']['C1'])})

    def test_shared_case_without_named_project_proofs_is_valid(self):
        design = self.shared_plan()
        for task in design['tasks']:
            del task['proofs']
        folder = Path('specs/001-trial')
        docs, mapping = design_files(design, 'example', folder)
        self.assertEqual(mapping['R1'][1], 'T1/C1, T2/C1')
        self.assertNotIn('Required proofs:', docs[folder / 'test-plan.md'])

    def test_task_column_lists_distinct_owners_in_schedule_order(self):
        proof = 'T2/C7, T2/C8, T10/C7, T11/C13'
        change = Change(Path('specs/001-trial'), {'mapping': {'R1': ['core', proof], 'R2': ['optional', 'T2/C1']}})
        for results in ({}, {'R1': ['passed', 'all checks passed']}):
            table = change.table(results)
            self.assertIn(f'| R1 | core | T2, T10, T11 | {proof} |', table)
            self.assertIn('| R2 | optional | T2 | T2/C1 |', table)

    def test_misspelled_case_proof_declaration_is_not_silently_dropped(self):
        design = self.shared_plan()
        design['tasks'][1]['proofs'].append('library')
        design['cases']['C1']['proof'] = ['consumer']
        with self.assertRaisesRegex(ValueError, 'C1.*proofs'):
            design_files(design, 'example', Path('specs/001-trial'), {'library': 'first', 'consumer': 'second'})

    def test_shared_case_with_disjoint_proofs_must_declare_its_needs(self):
        design = self.shared_plan()
        proofs = {'library': 'cargo test --lib', 'consumer': 'cargo test --test consumer'}
        with self.assertRaisesRegex(ValueError, r'C1.*T1.*T2.*proof'):
            design_files(design, 'example', Path('specs/001-trial'), proofs)
        design['cases']['C1']['proofs'] = []
        folder = Path('specs/001-trial')
        docs, mapping = design_files(design, 'example', folder, proofs)
        self.assertIn('full suite only', docs[folder / 'test-plan.md'])
        self.assertEqual(mapping['R1'][1], 'T1/C1, T2/C1')

    def test_shared_proof_is_valid_but_a_future_proof_is_not(self):
        folder = Path('specs/001-trial')
        design = self.shared_plan()
        proofs = {'library': 'cargo test --lib', 'consumer': 'cargo test --test consumer'}
        design['tasks'][1]['proofs'].append('library')
        design_files(design, 'example', folder, proofs)
        design['cases']['C1']['proofs'] = ['library']
        docs, _ = design_files(design, 'example', folder, proofs)
        self.assertIn('Required proofs: library', docs[folder / 'test-plan.md'])
        design['cases']['C1']['proofs'] = ['library', 'consumer']
        with self.assertRaisesRegex(ValueError, r'C1.*T1.*consumer'):
            design_files(design, 'example', folder, proofs)

    def test_single_case_requires_real_assigned_proofs_even_without_reuse(self):
        folder = Path('specs/001-trial')
        for invalid in (['consumer'], ['unknown'], ['library', 'library'], 'library', None):
            design = self.shared_plan()
            design['cases']['C1']['proofs'] = invalid
            design['cases']['C2'] = dict(DESIGN['cases']['C1'])
            design['tasks'][1]['cases'] = ['C2']
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, 'proof'):
                design_files(design, 'example', folder, {'library': 'first', 'consumer': 'second'})

    def test_implicit_shared_case_checks_all_owners_not_just_neighbors(self):
        design = self.shared_plan()
        design['tasks'][1]['proofs'].append('library')
        design['tasks'].append(dict(design['tasks'][1], id='T3', depends=['T2'], proofs=['consumer']))
        with self.assertRaisesRegex(ValueError, 'C1.*T1.*T2.*T3'):
            design_files(design, 'example', Path('specs/001-trial'), {'library': 'first', 'consumer': 'second'})

    def test_bad_proof_definitions_are_refused(self):
        for proofs in [{'name\n': 'cmd'}, {'valid': ' '}, {'valid': 'first\nsecond'}, ['cmd']]:
            with self.subTest(proofs=proofs), self.assertRaises(ValueError):
                project_files(dict(PROJECT, proofs=proofs), Path('specs'))
