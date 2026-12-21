import unittest
from planner import plan


class Base(unittest.TestCase):
    def test_baseline(self):
        values = plan()['planned_values']
        self.assertEqual(values['outputs']['base_name']['value'], 'keep')
        records = {r['address']: r for r in values['root_module']['resources']}
        self.assertEqual(records['terraform_data.baseline']['values']['input'], 'keep')
