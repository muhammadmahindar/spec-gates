import sqlite3
import tempfile
import unittest
from pathlib import Path

import migrate


class Upgrade(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'tickets.db'
        self.db = migrate.create(self.path)
        self.addCleanup(self.db.close)
        self.data = [(-4, '空', None), (7, 'a', ''), (59, 'b', '2021-10-31'), (6001, 'z', '0')]
        self.db.executemany('INSERT INTO tickets VALUES(?,?,?)', self.data)
        self.db.execute("INSERT INTO tickets VALUES(7011, 'removed', NULL)")
        self.db.execute('DELETE FROM tickets WHERE id=7011')
        self.db.execute("INSERT INTO notes VALUES(59, 'saved')")
        self.db.commit()

    def check_rows(self):
        self.assertEqual(self.db.execute('SELECT id,title,closed_at FROM tickets ORDER BY id').fetchall(), self.data)
        self.assertEqual(self.db.execute('SELECT * FROM notes').fetchall(), [(59, 'saved')])
        self.assertEqual(self.db.execute('PRAGMA foreign_key_check').fetchall(), [])
        self.assertEqual(self.db.execute('PRAGMA integrity_check').fetchone(), ('ok',))
        expected = sorted([7011, *(row[0] for row in self.data)])
        self.assertEqual([r[0] for r in self.db.execute('SELECT ticket_id FROM additions ORDER BY ticket_id')], expected)

    def test_backfill(self):
        migrate.apply(self.db, '002_up.sql')
        self.check_rows()
        self.assertEqual(self.db.execute('SELECT state FROM tickets ORDER BY id').fetchall(), [('open',), ('closed',), ('closed',), ('closed',)])
        self.assertEqual(self.db.execute('PRAGMA user_version').fetchone()[0], 2)
        self.assertEqual([r[2] for r in self.db.execute('PRAGMA index_info(tickets_state_id)')], ['state', 'id'])

    def test_clients(self):
        migrate.apply(self.db, '002_up.sql')
        self.db.execute("INSERT INTO tickets(title,closed_at) VALUES ('old','2026')")
        self.assertEqual(self.db.execute("SELECT state FROM tickets WHERE title='old'").fetchone(), ('open',))
        self.db.execute("UPDATE tickets SET state='closed' WHERE id=-4")
        self.assertEqual(self.db.execute('SELECT closed_at FROM tickets WHERE id=-4').fetchone(), (None,))
        for value in ('OPEN', '', 'other', None):
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute('UPDATE tickets SET state=? WHERE id=7', (value,))

    def test_roundtrip(self):
        migrate.apply(self.db, '002_up.sql')
        self.db.execute("INSERT INTO tickets VALUES(7000,'new',NULL,'closed')")
        self.data.append((7000,'new',None))
        self.db.commit()
        migrate.apply(self.db, '002_down.sql')
        self.check_rows()
        self.assertEqual([r[1] for r in self.db.execute('PRAGMA table_info(tickets)')], ['id','title','closed_at'])
        self.assertEqual(self.db.execute('PRAGMA user_version').fetchone(), (1,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO tickets(title) VALUES('new')")
        self.db.rollback()
        migrate.apply(self.db, '002_up.sql')
        self.check_rows()
        self.assertEqual(self.db.execute('SELECT state FROM tickets WHERE id=7000').fetchone(), ('open',))

    def test_atomic(self):
        for version, name in enumerate(('002_up.sql','002_down.sql'), 1):
            self.db.execute('PRAGMA user_version=17')
            with self.assertRaises(sqlite3.Error):
                migrate.apply(self.db, name)
            self.assertEqual(self.db.execute('PRAGMA user_version').fetchone(), (17,))
            self.db.execute(f'PRAGMA user_version={version}')
            before = list(self.db.iterdump()), self.db.execute('PRAGMA user_version').fetchone()
            broken = self.path.parent / 'broken.sql'
            broken.write_text(Path(name).read_text() + '\nSELECT * FROM missing_table;\n')
            with self.assertRaises(sqlite3.Error):
                migrate.apply(self.db, broken)
            self.assertEqual((list(self.db.iterdump()), self.db.execute('PRAGMA user_version').fetchone()), before)
            self.assertFalse(self.db.in_transaction)
            migrate.apply(self.db, name)


if __name__ == '__main__':
    unittest.main()
