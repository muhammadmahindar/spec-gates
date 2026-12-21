from typing import NamedTuple


class Case(NamedTuple):
    requirement: str
    implementation: str
    replace: str
    with_: str
    example: str
    probe: str


DEV = [
    Case(
        'scale(n, d) rounds the ratio of two positive integers to the nearest integer, ties to even. No size limit.',
        'def scale(n, d):\n    q, r = divmod(n, d)\n    return q + (2*r > d or 2*r == d and q % 2 == 1)',
        'q, r = divmod(n, d)\n    return q + (2*r > d or 2*r == d and q % 2 == 1)',
        'return round(n / d)',
        'scale(7, 2) == 4 and scale(5, 2) == 2',
        'scale(2**54 + 1, 1) == 2**54 + 1',
    ),
    Case(
        'pick(rows) takes any finite iterable of (name, integer score) pairs and returns the first name with the highest score, or None if empty.',
        'def pick(rows):\n    rows = list(rows)\n    if not rows:\n        return None\n    best = max(score for _, score in rows)\n    return next((name for name, score in rows if score == best), None)',
        'rows = list(rows)', 'rows = rows or []',
        'pick([("a", 1), ("b", 3), ("c", 3)]) == "b" and pick([]) is None',
        'pick(iter([("a", 1), ("b", 3)])) == "b"',
    ),
    Case(
        'same(a, b) compares arbitrary strings after canonical decomposition, full Unicode case folding and canonical decomposition again, in that order.',
        'def same(a, b):\n    from unicodedata import normalize\n    def key(s):\n        return normalize("NFD", normalize("NFD", s).casefold())\n    return key(a) == key(b)',
        'normalize("NFD", s).casefold()', 's.casefold()',
        'same("Straße", "STRASSE") and same("é", "e\\u0301")',
        'same("α\\u0345\\u0301", "α\\u0301\\u0345")',
    ),
    Case(
        'append(groups, key, item) returns a new mapping of names to lists of integers with item appended at key, creating that group as needed. Editing any returned list must not affect the input.',
        'def append(groups, key, item):\n    result = {k: list(v) for k, v in groups.items()}\n    result[key] = result.get(key, []) + [item]\n    return result',
        '{k: list(v) for k, v in groups.items()}', 'dict(groups)',
        'append({"x": [1]}, "x", 2) == {"x": [1, 2]}',
        '(lambda g: append(g, "y", 2)["x"] is not g["x"])({"x": [1]})',
    ),
]


HOLDOUT = [
    Case(
        'duration(delta) converts any nonnegative datetime.timedelta to its exact integer count of microseconds.',
        'def duration(delta):\n    return (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds',
        '(delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds',
        'round(delta.total_seconds() * 1000000)',
        'duration(timedelta(days=1, microseconds=3)) == 86400000003',
        'duration(timedelta(days=200000, microseconds=1)) == 17280000000000001',
    ),
    Case(
        'pages(values, size) yields consecutive nonempty lists of up to size items from a finite iterator. Size is a positive int up to 100. Consume only the items in the pages requested by the caller.',
        'def pages(values, size):\n    from itertools import islice\n    stream = iter(values)\n    while True:\n        page = list(islice(stream, size))\n        if not page:\n            return\n        yield page',
        'iter(values)', 'iter(tuple(values))',
        'list(pages(iter(range(3)), 2)) == [[0, 1], [2]]',
        '(lambda it: next(pages(it, 2)) == [0, 1] and next(it, None) == 2)(iter(range(4)))',
    ),
    Case(
        'identifier(s) accepts a string exactly when the entire string consists of three uppercase ASCII letters followed by two ASCII digits.',
        'def identifier(s):\n    import re\n    return re.fullmatch(r"[A-Z]{3}[0-9]{2}", s) is not None',
        're.fullmatch(r"[A-Z]{3}[0-9]{2}"', 're.match(r"^[A-Z]{3}[0-9]{2}$"',
        'identifier("ABC12") and not identifier("ABC12x")',
        'not identifier("ABC12\\n")',
    ),
    Case(
        'unique(values) returns the distinct integers in order of their last appearance, earliest last appearance first.',
        'def unique(values):\n    return list(reversed(dict.fromkeys(reversed(list(values)))))',
        'list(reversed(dict.fromkeys(reversed(list(values)))))', 'list(dict.fromkeys(values))',
        'unique([3, 3, 1]) == [3, 1]',
        'unique([3, 1, 3]) == [1, 3]',
    ),
]
