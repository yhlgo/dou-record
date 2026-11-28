import os
import shutil
import tempfile
import unittest

import cv2
import numpy as np

from card_counter.matcher import Matcher


class TestMatcher(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        # 创建一张模板图（白底 + 黑方块）
        tmpl = np.full((30, 20, 3), 255, dtype=np.uint8)
        cv2.rectangle(tmpl, (5, 5), (15, 25), (0, 0, 0), -1)
        cv2.imwrite(os.path.join(self.tmp, "3.png"), tmpl)
        self.cfg = {
            "matcher": {
                "templates_dir": self.tmp,
                "threshold": 0.8,
                "nms_iou": 0.3,
                "scales": [1.0],
            }
        }

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_recognize_single(self):
        img = np.full((100, 100, 3), 255, dtype=np.uint8)
        tmpl = cv2.imread(os.path.join(self.tmp, "3.png"))
        img[30:60, 20:40] = tmpl
        m = Matcher(self.cfg)
        self.assertIn("3", m.recognize(img))

    def test_recognize_none(self):
        img = np.full((100, 100, 3), 255, dtype=np.uint8)
        m = Matcher(self.cfg)
        self.assertEqual(m.recognize(img), [])

    def test_missing_templates(self):
        m = Matcher(self.cfg)
        missing = m.missing_templates()
        self.assertNotIn("3", missing)
        self.assertIn("4", missing)
        self.assertEqual(len(missing), 14)

    def test_ready(self):
        self.assertTrue(Matcher(self.cfg).ready)


if __name__ == "__main__":
    unittest.main()
