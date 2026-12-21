def handle(request, forward):
    if request['op'] == 'balance':
        return forward(request)
    if request['op'] != 'post':
        return {'error': 'unsupported'}
    result = forward(request)
    if result == {'error': 'unavailable'}:
        return forward(request)
    return result
