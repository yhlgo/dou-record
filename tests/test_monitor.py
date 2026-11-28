import unittest

from card_counter.deck import Deck
from card_counter.monitor import Monitor


class FakeCapture:
    """把预先给定的“图像”依次返回；这里的图像直接用点数列表代替。"""

    def __init__(self, frames):
        self.frames = frames
        self.i = 0

    def grab(self):
        frame = self.frames[self.i]
        self.i += 1
        return frame


class FakeRecognizer:
    def recognize(self, img):
        return img  # 直接把点数列表当作识别结果


def make_monitor(frames, confirm_frames=2):
    deck = Deck()
    config = {"monitor": {"interval": 0.0, "confirm_frames": confirm_frames}}
    monitor = Monitor(FakeCapture(frames), FakeRecognizer(), deck, config)
    return deck, monitor


class TestMonitor(unittest.TestCase):
    def test_no_count_before_confirm(self):
        deck, monitor = make_monitor([["3"]])
        self.assertEqual(monitor.step(), [])
        self.assertEqual(deck.played["3"], 0)

    def test_single_new_card_confirmed(self):
        deck, monitor = make_monitor([["3"], ["3"]])
        monitor.step()
        self.assertEqual(monitor.step(), ["3"])
        self.assertEqual(deck.played["3"], 1)

    def test_no_double_count_when_unchanged(self):
        deck, monitor = make_monitor([["3"], ["3"], ["3"], ["3"]])
        for _ in range(4):
            monitor.step()
        self.assertEqual(deck.played["3"], 1)

    def test_disappear_then_reappear_counts_once(self):
        deck, monitor = make_monitor([["3"], [], ["3"], ["3"]])
        for _ in range(4):
            monitor.step()
        self.assertEqual(deck.played["3"], 1)

    def test_count_increase(self):
        deck, monitor = make_monitor([["3"], ["3"], ["3", "3"], ["3", "3"]])
        for _ in range(4):
            monitor.step()
        self.assertEqual(deck.played["3"], 2)

    def test_respect_deck_limit(self):
        deck, monitor = make_monitor([["3"], ["3"]])
        deck.mark("3", 3)  # 已出 3 张，只剩 1 张
        monitor.step()
        self.assertEqual(monitor.step(), ["3"])
        self.assertEqual(deck.played["3"], 4)

        # 继续出现也不应再增加
        deck2, monitor2 = make_monitor([["3"], ["3"], ["3"], ["3"]])
        deck2.mark("3", 4)
        for _ in range(4):
            monitor2.step()
        self.assertEqual(deck2.played["3"], 4)

    def test_joker_counted(self):
        deck, monitor = make_monitor([["大王"], ["大王"]])
        monitor.step()
        self.assertEqual(monitor.step(), ["大王"])
        self.assertEqual(deck.played["大王"], 1)


if __name__ == "__main__":
    unittest.main()
