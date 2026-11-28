import unittest

from card_counter.deck import Deck, TOTAL_CARDS, TOTAL_PER_RANK, all_ranks


class TestDeck(unittest.TestCase):
    def test_initial_state(self):
        d = Deck()
        self.assertEqual(d.total_remaining(), TOTAL_CARDS)
        self.assertEqual(d.total_played(), 0)

    def test_all_ranks_count(self):
        self.assertEqual(sum(TOTAL_PER_RANK.values()), TOTAL_CARDS)
        self.assertEqual(len(all_ranks()), 15)  # 13 个点数 + 2 个王

    def test_mark_and_remaining(self):
        d = Deck()
        d.mark("3", 2)
        self.assertEqual(d.remaining("3"), 2)
        self.assertEqual(d.total_played(), 2)
        self.assertEqual(d.total_remaining(), TOTAL_CARDS - 2)

    def test_mark_jokers(self):
        d = Deck()
        d.mark("大王")
        d.mark("小王")
        self.assertEqual(d.remaining("大王"), 0)
        self.assertEqual(d.remaining("小王"), 0)

    def test_exceed_limit(self):
        d = Deck()
        d.mark("3", 4)
        with self.assertRaises(ValueError):
            d.mark("3")

    def test_unknown_rank(self):
        d = Deck()
        with self.assertRaises(ValueError):
            d.mark("1")

    def test_unmark(self):
        d = Deck()
        d.mark("A", 3).unmark("A")
        self.assertEqual(d.remaining("A"), 2)

    def test_unmark_negative(self):
        d = Deck()
        with self.assertRaises(ValueError):
            d.unmark("K")

    def test_gone_ranks(self):
        d = Deck()
        d.mark("2", 4)
        self.assertIn("2", d.gone_ranks())
        self.assertNotIn("3", d.gone_ranks())

    def test_reset(self):
        d = Deck()
        d.mark("K", 4).reset()
        self.assertEqual(d.total_remaining(), TOTAL_CARDS)


if __name__ == "__main__":
    unittest.main()
