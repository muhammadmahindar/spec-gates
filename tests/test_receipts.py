import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from engine_review import blockers, validate


class Receipts(unittest.TestCase):
    def receipt(self, contract, **fields):
        result = dict(verdict='PASS', evidence='Ran the stated check', findings=[])
        result.update(fields)
        return validate(json.dumps(result) + '\nEND OF REVIEW', contract)

    def test_empty_claims_are_not_a_way_to_skip_survivors(self):
        contract = {'role': 'correctness', 'claims': {}}
        answer = self.receipt(contract, claims=[], survivors={'S1': 'exact mutation evidence'})
        self.assertEqual(answer['claims'], {})
        self.assertIn('S1', answer['survivors'])
        with self.assertRaises(ValueError):
            self.receipt(contract, claims=[])
        with self.assertRaises(ValueError):
            self.receipt(dict(contract, claims={'M1': ''}), claims=[], survivors={})
        with self.assertRaises(ValueError):
            self.receipt(dict(contract, claims={'M1': ''}), claims={'M2': 'valid'}, survivors={})

    def test_mandatory_checks_cannot_be_downgraded_by_pass(self):
        for contract, response in [
            ({'check': 'spec'}, {'comparison': 'DIFFERS'}),
            ({'claims': {'M1': ''}}, {'claims': {'M1': 'invalid'}}),
            ({'fixes': {'F1': ''}}, {'fixes': {'F1': 'partly resolved'}}),
            ({}, {'findings': [{'severity': 'blocker', 'problem': 'bad', 'where': 'here', 'evidence': 'condition'}]}),
        ]:
            with self.subTest(contract=contract):
                self.assertTrue(blockers(self.receipt(contract, **response)))

    def test_late_discoveries_cannot_hide_in_an_unstructured_report(self):
        for role in ('drift', 'requirement-audit', 'done-table'):
            with self.subTest(role=role):
                contract = {'role': role, 'survivors': {}}
                with self.assertRaises(ValueError):
                    self.receipt(contract)
                self.assertEqual(self.receipt(contract, survivors={})['survivors'], {})

    def test_incomplete_and_ambiguous_reports_are_not_clean(self):
        for text in ['{}', '{"verdict":"PASS"}', '{"verdict":"FIX","verdict":"PASS","evidence":"x","findings":[]}', 'NO FINDINGS']:
            with self.subTest(text=text), self.assertRaises(ValueError):
                validate(text + '\nEND OF REVIEW', {})
        with self.assertRaises(ValueError):
            self.receipt({'rows': ['R1']}, rows={'R1': ['passed but unclear', 'probably']}, tests='passed', build='passed')
        with self.assertRaises(ValueError):
            self.receipt({'rows': ['R1']}, rows={'R1': ['passed', '']}, tests='passed', build='passed')
        with self.assertRaises(ValueError):
            self.receipt({'fixes': {'F1': '', 'F2': ''}}, fixes={'F1': 'resolved'})

    def test_no_unrequested_approval_or_extra_verdict(self):
        for extra in [{'comparison':'MATCHES'}, {'fixes':{'F1':'resolved'}}, {'verdict':'PASS','claims':{'M1':'valid'}}, {'role':'claim-check'}, {'rows': {'R1': ['passed','x']}}]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.receipt({'role': 'scope'}, **extra)
