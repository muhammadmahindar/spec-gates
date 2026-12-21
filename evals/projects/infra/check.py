import unittest
from planner import plan


class Workers(unittest.TestCase):
    def verify(self, workers=None):
        expected = {} if workers is None else workers
        state = (plan() if workers is None else plan(workers))['planned_values']
        self.assertEqual(state['outputs']['base_name']['value'], 'keep')
        self.assertEqual(state['outputs']['worker_counts']['value'], expected)
        records = {r['address']: r['values']['input'] for r in state['root_module']['resources']}
        self.assertEqual(records.pop('terraform_data.baseline'), 'keep')
        self.assertEqual(records, {f'terraform_data.worker["{k}"]': {'name': k, 'replicas': v} for k, v in expected.items()})

    def test_defaults(self):
        self.verify()
        self.verify({})

    def test_identity(self):
        self.verify({'a': 1, 'x' * 24: 8, 'r-9': 3})
        self.verify({'r-9': 3, 'a': 1})

    def test_names(self):
        plan({'valid': 4})
        for name in ['', 'x' * 25, '-a', 'A', '💡', 'a_b', '3s']:
            with self.assertRaises(ValueError):
                plan({name: 4})

    def test_counts(self):
        plan({'good': 3})
        with self.assertRaises(ValueError):
            plan(None)
        for n in [0, 9, 2.25, None]:
            with self.assertRaises(ValueError):
                plan({'good': 3, 'bad': n})


if __name__ == '__main__':
    unittest.main()
