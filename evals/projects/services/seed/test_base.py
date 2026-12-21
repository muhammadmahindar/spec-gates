import tempfile
import unittest
from pathlib import Path

from cluster import Cluster


class Baseline(unittest.TestCase):
    def test_legacy(self):
        with tempfile.TemporaryDirectory() as tmp, Cluster(Path(tmp)/'db') as cluster:
            self.assertEqual(cluster.send({'op':'balance','account':'a'}), {'balance':0})
            self.assertEqual(cluster.send({'op':'unknown'}), {'error':'unsupported'})
            self.assertEqual(cluster.posts, 0)
