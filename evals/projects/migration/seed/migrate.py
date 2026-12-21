import sqlite3
from pathlib import Path


def apply(db, name):
    if db.in_transaction:
        raise ValueError('caller must commit writes first')
    sql = Path(name).read_text(encoding='utf-8')
    try:
        db.executescript('BEGIN IMMEDIATE;\n' + sql + '\nCOMMIT;')
    except sqlite3.Error:
        db.rollback()
        raise


def create(path=':memory:'):
    db = sqlite3.connect(path)
    db.execute('PRAGMA foreign_keys=ON')
    apply(db, '001.sql')
    return db
