import unittest

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from furigana_overlay.pipeline import BALANCED, EVERYTHING, STRICT, Pipeline, is_real_text


class PipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pipeline = Pipeline(None)

    def read(self, text, strictness=BALANCED):
        image = Image.new("RGB", (600, 100), "white")
        font = ImageFont.truetype("C:/Windows/Fonts/YuGothM.ttc", 32)
        ImageDraw.Draw(image).text((20, 25), text, font=font, fill="black")
        return self.pipeline.run(np.array(image)[:, :, ::-1].copy(), strictness)

    def test_reads_kanji_and_places_it(self):
        labels = self.read("新しい仕事")
        self.assertEqual([(l.surface, l.text) for l in labels], [("新", "あたら"), ("仕事", "しごと")])
        self.assertLess(abs(labels[0].x - 20), 10)
        self.assertGreater(labels[1].x, 100)

    def test_icon_filter(self):
        for text in ("小", "小×", "田 Settings", "小 12"):   # how icons are typically read
            self.assertTrue(is_real_text(text, EVERYTHING), text)
            self.assertFalse(is_real_text(text, BALANCED), text)
            self.assertFalse(is_real_text(text, STRICT), text)
        for text in ("設定", "火の", "音量 50%"):
            self.assertTrue(is_real_text(text, BALANCED), text)
            self.assertTrue(is_real_text(text, STRICT), text)
        self.assertTrue(is_real_text("3階", BALANCED))
        self.assertFalse(is_real_text("3階", STRICT))

    def test_lone_kanji_needs_the_filter_off(self):
        self.assertEqual(self.read("駅"), [])
        self.assertEqual([l.text for l in self.read("駅", strictness=EVERYTHING)], ["えき"])

    def test_screen_without_text(self):
        self.assertEqual(self.read(""), [])

    def test_text_without_kanji(self):
        self.assertEqual(self.read("Hello world"), [])


if __name__ == "__main__":
    unittest.main()
