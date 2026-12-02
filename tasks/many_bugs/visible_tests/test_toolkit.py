import unittest

from toolkit import calendar_util, lru, matrix, numutil, rle, roman, stats, textutil


class TextUtil(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(textutil.slugify("  Hello, World! 2024 "), "hello-world-2024")

    def test_wrap(self):
        self.assertEqual(textutil.wrap("aa bb cc", 5), ["aa bb", "cc"])
        self.assertEqual(textutil.wrap("abc de", 5), ["abc", "de"])
        self.assertRaises(ValueError, textutil.wrap, "a", 0)

    def test_count_words(self):
        self.assertEqual(textutil.count_words("Don't stop, don't!"), {"don't": 2, "stop": 1})


class NumUtil(unittest.TestCase):
    def test_clamp(self):
        self.assertEqual(numutil.clamp(5, 0, 3), 3)
        self.assertEqual(numutil.clamp(-1, 0, 3), 0)

    def test_gcd_lcm(self):
        self.assertEqual(numutil.gcd(4, -6), 2)
        self.assertEqual(numutil.lcm(-4, 6), 12)

    def test_is_prime(self):
        self.assertEqual([n for n in range(-2, 12) if numutil.is_prime(n)], [2, 3, 5, 7, 11])
        self.assertFalse(numutil.is_prime(9))


class Roman(unittest.TestCase):
    def test_to_roman(self):
        self.assertEqual(roman.to_roman(1994), "MCMXCIV")
        self.assertEqual(roman.to_roman(1), "I")
        self.assertRaises(ValueError, roman.to_roman, 4000)

    def test_from_roman(self):
        self.assertEqual(roman.from_roman("mcmxciv"), 1994)
        self.assertRaises(ValueError, roman.from_roman, "IIII")


class Rle(unittest.TestCase):
    def test_round_trip(self):
        self.assertEqual(rle.encode("aaabcc"), "3a1b2c")
        self.assertEqual(rle.decode("12a"), "a" * 12)
        self.assertRaises(ValueError, rle.decode, "3a2")


class Stats(unittest.TestCase):
    def test_mean_median_mode(self):
        self.assertEqual(stats.mean([1, 2]), 1.5)
        self.assertEqual(stats.median([3, 1, 2]), 2)
        self.assertEqual(stats.median([4, 1, 3, 2]), 2.5)
        self.assertEqual(stats.mode([3, 1, 3, 1, 2]), 1)


class Calendar(unittest.TestCase):
    def test_leap_and_days(self):
        self.assertTrue(calendar_util.is_leap(2000))
        self.assertEqual(calendar_util.days_in_month(2023, 2), 28)
        self.assertEqual(calendar_util.day_of_year(2024, 3, 1), 61)
        self.assertRaises(ValueError, calendar_util.day_of_year, 2023, 2, 30)


class Matrix(unittest.TestCase):
    def test_ops(self):
        self.assertEqual(matrix.identity(2), [[1, 0], [0, 1]])
        self.assertEqual(matrix.transpose([[1, 2, 3]]), [[1], [2], [3]])
        self.assertEqual(matrix.multiply([[1, 2], [3, 4]], [[5, 6], [7, 8]]), [[19, 22], [43, 50]])
        self.assertEqual(matrix.multiply([[1, 2, 3]], [[1], [1], [1]]), [[6]])


class Lru(unittest.TestCase):
    def test_eviction(self):
        c = lru.LRUCache(2)
        c.put("a", 1); c.put("b", 2); c.get("a"); c.put("c", 3)
        self.assertEqual((c.get("a"), c.get("b"), c.get("c")), (1, None, 3))

    def test_update_refreshes(self):
        c = lru.LRUCache(2)
        c.put("a", 1); c.put("b", 2); c.put("a", 10); c.put("c", 3)
        self.assertEqual((c.get("a"), c.get("b"), len(c)), (10, None, 2))


if __name__ == "__main__":
    unittest.main()
