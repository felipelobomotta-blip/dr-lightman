"""Conservative two-pass English numeric transcript check."""

import re

# Only written integers and standalone English cardinal numbers below twenty.
SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
MULTIPLIERS = set(
    "twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion".split()
)


def integers(text):
    parts = re.findall(r"\d+(?:[,.]\d+)*|[a-z]+", text.lower())
    values = set()
    for i, w in enumerate(parts):
        if w.isdecimal() and len(w) <= 4:
            values.add(int(w))
        elif w in SMALL and not MULTIPLIERS.intersection(parts[max(0, i - 1) : i + 2]):
            values.add(SMALL.index(w))
    return values


def corroborate(short, wide, options):
    if (
        len(options) != 2
        or not all(type(n) is int and 1 <= n <= 9999 for n in options)
        or options[0] == options[1]
    ):
        raise ValueError("Two distinct positive integer options required")
    a, b = (integers(t) & set(options) for t in (short, wide))
    if a != b or len(a) != 1:
        return None
    return "AB"[options.index(next(iter(a)))]
