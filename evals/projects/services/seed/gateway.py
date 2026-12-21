def handle(request, forward):
    if request['op'] == 'balance':
        return forward(request)
    return {'error': 'unsupported'}
