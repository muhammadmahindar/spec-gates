import sqlite3
import tempfile
import unittest
from pathlib import Path

from cluster import Cluster
from store import handle


def credit(amount=5, account='a', key='x'):
    return {'op':'credit', 'event_id':key, 'account':account, 'value':amount}


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'test.db'

    def test_lost(self):
        with Cluster(self.path, drops=1) as worker:
            self.assertEqual(len(set(worker.pids)), 3)
            self.assertEqual(worker.send(credit()), {'balance':5})
            self.assertEqual(worker.posts, 2)
            self.assertEqual(worker.send({'op':'balance','account':'a'}), {'balance':5})

    def test_exhaustion(self):
        with Cluster(self.path, drops=3) as worker:
            self.assertEqual(worker.send(credit()), {'error':'unavailable'})
            self.assertEqual(worker.posts, 2)
        with Cluster(self.path) as worker:
            self.assertEqual(worker.send(credit()), {'balance':5})
            self.assertEqual(worker.posts, 1)

    def test_persistence(self):
        with Cluster(self.path) as worker:
            self.assertEqual(worker.send(credit()), {'balance':5})
            self.assertEqual(worker.send(credit(-7, key='y')), {'balance':-2})
            self.assertEqual(worker.send(credit(13, account='b')), {'balance':13})
            self.assertEqual(worker.send(credit(0, 'a:b', 'x')), {'balance':0})
            self.assertEqual(worker.send(credit(7, 'a', 'b:x')), {'balance':5})
            self.assertEqual(worker.send(credit(10, key='z')), {'balance':15})
        with Cluster(self.path) as worker:
            self.assertEqual(worker.send(credit()), {'balance':5})
            self.assertEqual(worker.send(credit(7)), {'error':'conflict'})
            self.assertEqual(worker.posts, 2)
            self.assertEqual(worker.send({'op':'balance','account':'a'}), {'balance':15})

    def test_protocol(self):
        import gateway
        import relay
        attempts = []
        def unavailable(message):
            attempts.append(dict(message))
            return {'error': 'unavailable'}
        read = {'op': 'balance', 'account': 'a'}
        self.assertEqual(relay.handle(read, unavailable), {'error': 'unavailable'})
        self.assertEqual(attempts, [read])
        attempts.clear()
        self.assertEqual(gateway.handle(credit(-4, key='  x '), unavailable), {'error': 'unavailable'})
        self.assertEqual(attempts, [{'op': 'post', 'account': 'a', 'amount': -4, 'id': '  x '}])

    def test_atomic(self):
        with Cluster(self.path, start='store') as worker:
            self.assertEqual(worker.send({'op':'balance', 'account':'a'}), {'balance':0})
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        db.execute("CREATE TRIGGER interrupted BEFORE INSERT ON receipts BEGIN SELECT RAISE(ABORT,'fault'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            handle({'op':'post','account':'a','id':'x','amount':2}, db)
        self.assertEqual(db.execute('SELECT count(*) FROM accounts').fetchone(), (0,))
        self.assertEqual(db.execute('SELECT count(*) FROM receipts').fetchone(), (0,))


if __name__ == '__main__':
    unittest.main()
