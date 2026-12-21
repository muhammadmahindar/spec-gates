def handle(request, forward):
    if request['op'] == 'balance':
        return forward(request)
    if request['op'] == 'credit':
        return forward({'op':'post', 'account':request['account'], 'id':request['event_id'], 'amount':request['value']})
    return {'error': 'unsupported'}
