def handle(request, db):
    if request['op'] == 'balance':
        row = db.execute('SELECT total FROM accounts WHERE name=?', (request['account'],)).fetchone()
        return {'balance': row[0] if row else 0}
    if request['op'] != 'post':
        return {'error': 'unsupported'}
    account, key, amount = request['account'], request['id'], request['amount']
    with db:
        saved = db.execute('SELECT amount,balance FROM receipts WHERE account=? AND id=?', (account, key)).fetchone()
        if saved is not None:
            if saved[0] != amount:
                return {'error': 'conflict'}
            return {'balance': saved[1]}
        db.execute('INSERT INTO accounts VALUES(?,?) ON CONFLICT(name) DO UPDATE SET total=total+excluded.total', (account, amount))
        total = db.execute('SELECT total FROM accounts WHERE name=?', (account,)).fetchone()[0]
        db.execute('INSERT INTO receipts VALUES(?,?,?,?)', (account, key, amount, total))
        return {'balance': total}
