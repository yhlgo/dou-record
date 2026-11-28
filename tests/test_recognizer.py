import unittest

from card_counter.recognizer import parse_ranks


class TestParseRanks(unittest.TestCase):
    def test_single_digit(self):
        self.assertEqual(parse_ranks("3"), ["3"])

    def test_ten(self):
        self.assertEqual(parse_ranks("10"), ["10"])

    def test_face_ranks(self):
        self.assertEqual(parse_ranks("J Q K A 2"), ["J", "Q", "K", "A", "2"])

    def test_concatenated(self):
        self.assertEqual(parse_ranks("A2"), ["A", "2"])

    def test_ten_before_digits(self):
        self.assertEqual(parse_ranks("10 3"), ["10", "3"])

    def test_big_joker(self):
        self.assertEqual(parse_ranks("大王"), ["大王"])

    def test_small_joker(self):
        self.assertEqual(parse_ranks("小王"), ["小王"])

    def test_bare_joker_defaults_small(self):
        self.assertEqual(parse_ranks("王"), ["小王"])

    def test_merged_jokers(self):
        self.assertEqual(parse_ranks("大王小王3"), ["大王", "小王", "3"])

    def test_ignore_non_rank(self):
        self.assertEqual(parse_ranks("hello 1 0"), [])

    def test_lowercase_face(self):
        self.assertEqual(parse_ranks("jq"), ["J", "Q"])


if __name__ == "__main__":
    unittest.main()
