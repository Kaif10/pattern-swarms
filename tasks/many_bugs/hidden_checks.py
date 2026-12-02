# Hidden checks, run by swarmbench.task.run_checks (which defines `check` and `raises`). Not given to agents.
# They cover everything the visible tests do, plus more edge cases from SPEC.md.
from toolkit import calendar_util, lru, matrix, numutil, rle, roman, stats, textutil


@check
def slugify():
    assert textutil.slugify("  Hello, World! 2024 ") == "hello-world-2024"
    assert textutil.slugify("!!") == "" and textutil.slugify("A--B") == "a-b"


@check
def wrap():
    assert textutil.wrap("aa bb cc", 5) == ["aa bb", "cc"]
    assert textutil.wrap("abc de", 6) == ["abc de"] and textutil.wrap("", 3) == []
    assert textutil.wrap("abc de", 5) == ["abc", "de"]
    assert textutil.wrap("tiny enormousword x", 4) == ["tiny", "enormousword", "x"]
    assert raises(ValueError, textutil.wrap, "a", 0)


@check
def count_words():
    assert textutil.count_words("Don't stop, don't!") == {"don't": 2, "stop": 1}
    assert textutil.count_words("It's IT's") == {"it's": 2}


@check
def clamp():
    assert numutil.clamp(5, 0, 3) == 3 and numutil.clamp(-1, 0, 3) == 0 and numutil.clamp(2, 0, 3) == 2
    assert raises(ValueError, numutil.clamp, 1, 3, 0)


@check
def gcd_lcm():
    assert numutil.gcd(4, -6) == 2 and numutil.gcd(-4, -6) == 2 and numutil.gcd(0, 0) == 0
    assert numutil.lcm(-4, 6) == 12 and numutil.lcm(0, 5) == 0 and numutil.lcm(21, 6) == 42


@check
def is_prime():
    assert [n for n in range(-3, 30) if numutil.is_prime(n)] == [2, 3, 5, 7, 11, 13, 17, 19, 23, 29]
    assert not numutil.is_prime(25) and not numutil.is_prime(49) and numutil.is_prime(97)


@check
def to_roman():
    assert roman.to_roman(1994) == "MCMXCIV" and roman.to_roman(1) == "I" and roman.to_roman(3999) == "MMMCMXCIX"
    assert roman.to_roman(900) == "CM" and roman.to_roman(44) == "XLIV"
    assert raises(ValueError, roman.to_roman, 4000) and raises(ValueError, roman.to_roman, 0)
    assert raises(ValueError, roman.to_roman, 2.0)


@check
def from_roman():
    assert roman.from_roman("mcmxciv") == 1994 and roman.from_roman("CM") == 900
    for bad in ["IIII", "VV", "IC", "MMMM", ""]:
        assert raises(ValueError, roman.from_roman, bad), bad


@check
def rle_codec():
    assert rle.encode("aaabcc") == "3a1b2c" and rle.encode("") == "" and rle.encode("x") == "1x"
    assert rle.decode("12a") == "a" * 12 and rle.decode("1x2y") == "xyy"
    assert rle.decode(rle.encode("zzzzzzzzzzzzq")) == "zzzzzzzzzzzzq"
    assert raises(ValueError, rle.decode, "3a2") and raises(ValueError, rle.decode, "a")


@check
def mean():
    assert stats.mean([1, 2]) == 1.5 and stats.mean([5]) == 5
    assert raises(ValueError, stats.mean, [])


@check
def median():
    assert stats.median([3, 1, 2]) == 2 and stats.median([4, 1, 3, 2]) == 2.5 and stats.median([7, 1]) == 4
    assert raises(ValueError, stats.median, [])


@check
def mode():
    assert stats.mode([3, 1, 3, 1, 2]) == 1 and stats.mode([5, 5, 2]) == 5 and stats.mode([9]) == 9
    assert raises(ValueError, stats.mode, [])


@check
def leap_years():
    assert calendar_util.is_leap(2000) and calendar_util.is_leap(2024)
    assert not calendar_util.is_leap(1900) and not calendar_util.is_leap(2023)


@check
def days_in_month():
    assert calendar_util.days_in_month(2023, 2) == 28 and calendar_util.days_in_month(2024, 2) == 29
    assert calendar_util.days_in_month(2023, 4) == 30 and calendar_util.days_in_month(2023, 12) == 31
    assert raises(ValueError, calendar_util.days_in_month, 2023, 13)


@check
def day_of_year():
    assert calendar_util.day_of_year(2024, 3, 1) == 61 and calendar_util.day_of_year(2023, 1, 1) == 1
    assert calendar_util.day_of_year(2023, 12, 31) == 365
    assert raises(ValueError, calendar_util.day_of_year, 2023, 2, 30)


@check
def matrix_ops():
    assert matrix.identity(3) == [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    assert matrix.transpose([[1, 2, 3]]) == [[1], [2], [3]] and matrix.transpose([[1, 2], [3, 4]]) == [[1, 3], [2, 4]]
    assert matrix.multiply([[1, 2], [3, 4]], [[5, 6], [7, 8]]) == [[19, 22], [43, 50]]
    assert matrix.multiply([[1, 2, 3]], [[1], [1], [1]]) == [[6]]
    assert raises(ValueError, matrix.multiply, [[1, 2]], [[1, 2]]) and raises(ValueError, matrix.multiply, [], [[1]])


@check
def lru_cache():
    c = lru.LRUCache(2)
    c.put("a", 1); c.put("b", 2); c.get("a"); c.put("c", 3)
    assert (c.get("a"), c.get("b"), c.get("c"), len(c)) == (1, None, 3, 2)
    d = lru.LRUCache(2)
    d.put("a", 1); d.put("b", 2); d.put("a", 10); d.put("c", 3)
    assert (d.get("a"), d.get("b"), len(d)) == (10, None, 2)
    one = lru.LRUCache(1)
    one.put("x", 1); assert one.get("x") == 1 and len(one) == 1
    assert raises(ValueError, lru.LRUCache, 0) and one.get("missing", 7) == 7
