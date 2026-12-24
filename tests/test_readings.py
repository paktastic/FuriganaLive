import unittest

from furigana_overlay.readings import Reader, align


class ReadingsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader = Reader()

    def check(self, text, *expected):
        got = [(text[s:e], r) for s, e, r in self.reader.annotate(text)]
        self.assertEqual(got, list(expected))

    def test_okurigana_is_left_out(self):
        self.assertEqual(align("食べ物", "たべもの"), [(0, 1, "た"), (2, 3, "もの")])
        self.check("本を読んだ", ("本", "ほん"), ("読", "よ"))

    def test_reading_depends_on_the_word(self):
        self.check("今日は大人", ("今日", "きょう"), ("大人", "おとな"))

    def test_katakana_in_a_word(self):
        self.check("消しゴム", ("消", "け"))

    def test_overrides(self):
        self.check("お父さんは一日中", ("父", "とう"), ("一日中", "いちにちじゅう"))
        self.check("一人", ("一人", "ひとり"))
        self.check("日本語", ("日本語", "にほんご"))

    def test_eleven_people_is_not_hitori(self):
        self.assertNotIn("ひとり", [r for _, _, r in self.reader.annotate("十一人")])

    def test_overrides_match_whole_words(self):
        self.check("日本橋に", ("日本橋", "にほんばし"))
        self.check("一人暮らし", ("一人暮", "ひとりぐ"))

    def test_katakana_read_as_kanji(self):
        for seen, real in (("テ二ス", "テニス"), ("力メラ", "カメラ"), ("アメリ力", "アメリカ"), ("口ボット", "ロボット"),
                           ("工ネルギー", "エネルギー"), ("夕クシー", "タクシー"), ("二ーア", "ニーア"), ("3力月", "3カ月")):
            self.assertEqual(self.reader.fix_katakana(seen), real)

    def test_real_kanji_beside_katakana_stay(self):
        for text in ("二人", "入口", "ビール工場", "チーム力が", "二ページ", "三キロ", "バス二台", "ビル二つ", "一メートル", "夕方",
                     "千円", "工場でカメラ", "コーヒー一杯", "プロ力士"):
            self.assertEqual(self.reader.fix_katakana(text), text)

    def test_spaces_and_no_kanji(self):
        self.check("設定 保存", ("設定", "せってい"), ("保存", "ほぞん"))
        self.check("Hello テスト ひらがな")


if __name__ == "__main__":
    unittest.main()
