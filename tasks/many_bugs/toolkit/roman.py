VALUES = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
          (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def to_roman(n):
    if not isinstance(n, int) or not 1 <= n <= 3999:
        raise ValueError("n must be an integer from 1 to 3999")
    out = []
    for value, symbol in VALUES:
        while n >= value:
            out.append(symbol)
            n -= value
    return "".join(out)


def from_roman(s):
    if not isinstance(s, str) or not s:
        raise ValueError("empty numeral")
    n = 0
    rest = s.upper()
    for value, symbol in VALUES:
        while rest.startswith(symbol):
            n += value
            rest = rest[len(symbol):]
    if rest or to_roman(n) != s.upper():
        raise ValueError(f"invalid numeral: {s}")
    return n
