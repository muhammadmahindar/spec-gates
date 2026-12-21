def handle(request, db):
    if request['op'] == 'balance':
        row = db.execute('SELECT total FROM accounts WHERE name=?', (request['account'],)).fetchone()
        return {'balance': row[0] if row else 0}
    return {'error': 'unsupported'}
