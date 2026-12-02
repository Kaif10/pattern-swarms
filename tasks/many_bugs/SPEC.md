# toolkit: specification

Eight independent modules. None imports another. Every function raises `ValueError` where stated.

## toolkit.textutil
- `slugify(text) -> str`: lowercase the text; every maximal run of letters a-z and digits 0-9 becomes a word; join the words with single hyphens. No leading or trailing hyphens. `slugify("  Hello, World! 2024 ") == "hello-world-2024"`; `slugify("!!") == ""`.
- `wrap(text, width) -> list[str]`: split the text into words on whitespace and fill lines greedily: a word is added to the current line, separated by one space, if the line's length stays at most `width`; otherwise the word starts a new line. A word longer than `width` sits alone on its own line. Returns the list of lines (empty list for empty text). `width < 1` raises ValueError. `wrap("aa bb cc", 5) == ["aa bb", "cc"]`.
- `count_words(text) -> dict[str, int]`: lowercase the text; a word is a maximal run of letters a-z and apostrophes; return how often each word occurs. `count_words("Don't stop, don't!") == {"don't": 2, "stop": 1}`.

## toolkit.numutil
- `clamp(x, lo, hi)`: `x` limited to the range `[lo, hi]`. `lo > hi` raises ValueError.
- `gcd(a, b) -> int`: greatest common divisor, always non-negative; `gcd(0, 0) == 0`; `gcd(4, -6) == 2`.
- `lcm(a, b) -> int`: least common multiple, always non-negative; 0 if either argument is 0; `lcm(-4, 6) == 12`.
- `is_prime(n) -> bool`: True for primes; False for every integer below 2.

## toolkit.roman
- `to_roman(n) -> str`: standard Roman numerals with subtractive forms (CM, CD, XC, XL, IX, IV) for integers 1 to 3999 inclusive. Anything else (including non-integers and 4000) raises ValueError. `to_roman(1994) == "MCMXCIV"`.
- `from_roman(s) -> int`: inverse of `to_roman`, case-insensitive. Raises ValueError for an empty string, a non-string, or any string that is not the canonical numeral of its value (so "IIII", "VV", "IC" and "MMMM" are invalid).

## toolkit.rle
- `encode(s) -> str`: run-length encoding: each maximal run of one character becomes its length followed by the character. `encode("aaabcc") == "3a1b2c"`; `encode("") == ""`. Input contains no digits.
- `decode(s) -> str`: inverse of `encode`. Counts may have several digits (`decode("12a") == "a" * 12`). A character with no count before it, or a count at the end with no character after it, raises ValueError.

## toolkit.stats
All three raise ValueError for empty data.
- `mean(xs) -> float`: arithmetic mean (true division).
- `median(xs)`: middle value of the sorted data; for an even count, the mean of the two middle values.
- `mode(xs)`: most frequent value; if several are equally frequent, the smallest of them.

## toolkit.calendar_util
Gregorian calendar.
- `is_leap(year) -> bool`: divisible by 4, except century years, which are leap only when divisible by 400.
- `days_in_month(year, month) -> int`: 28-31; February has 29 days in leap years. `month` outside 1-12 raises ValueError.
- `day_of_year(year, month, day) -> int`: 1 for January 1st. A day outside the month's range raises ValueError.

## toolkit.matrix
Matrices are lists of rows (lists of numbers).
- `identity(n)`: n x n identity matrix.
- `transpose(m)`: rows become columns.
- `multiply(a, b)`: matrix product. Raises ValueError if either matrix is empty or the number of columns of `a` differs from the number of rows of `b`.

## toolkit.lru
- `LRUCache(capacity)`: `capacity < 1` raises ValueError.
- `get(key, default=None)`: the cached value, or `default` if absent. A successful get makes the key the most recently used.
- `put(key, value)`: insert or update; the key becomes the most recently used. If the cache then holds more than `capacity` keys, the least recently used key is evicted.
- `len(cache)`: number of keys held.
