import sqlite3
import unittest

import migrate


class Base(unittest.TestCase):
    def test_original_store(self):
        db = migrate.create()
        self.addCleanup(db.close)
        self.assertEqual(db.execute('PRAGMA user_version').fetchone(), (1,))
        db.execute("INSERT INTO tickets(title) VALUES('first')")
        self.assertEqual(db.execute('SELECT * FROM tickets').fetchall(), [(1, 'first', None)])
        self.assertEqual(db.execute('SELECT * FROM additions').fetchall(), [(1,)])
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("INSERT INTO tickets(title) VALUES('first')")
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("INSERT INTO notes VALUES (99, 'none')")
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute('INSERT INTO tickets(title) VALUES(NULL)')
