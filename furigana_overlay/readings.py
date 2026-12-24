"""Turn Japanese text into furigana: which characters get which reading."""
import re

import fugashi

KANJI = "一-鿿㐀-䶿々〆"
HAS_KANJI = re.compile(f"[{KANJI}]")
RUNS = re.compile(f"[{KANJI}]+|[^{KANJI}]+")

# Compounds whose reading the tokenizer gets wrong because it splits them.
# Add your own here; the text is matched exactly and longer entries win.
OVERRIDES = {
    "お父さん": "おとうさん",
    "お母さん": "おかあさん",
    "お兄さん": "おにいさん",
    "お姉さん": "おねえさん",
    "一日中": "いちにちじゅう",
    "一人": "ひとり",
    "二人": "ふたり",
    "一人前": "いちにんまえ",
    "二人前": "ににんまえ",
    "世界中": "せかいじゅう",
    "日本": "にほん",   # the dictionary prefers にっぽん
    "日本語": "にほんご",
    "日本人": "にほんじん",
}
_OVERRIDE_RE = re.compile("|".join(sorted(map(re.escape, OVERRIDES), key=len, reverse=True)))


# Kanji that look the same as a katakana letter, so the text reader mixes them up.
LOOKALIKES = dict(zip("二力口工夕卜八千才三一〆", "ニカロエタトハチオミーメ"))
_MIXED_RUN = re.compile(f"[ァ-ヺー{''.join(LOOKALIKES)}]+")
_KATAKANA = re.compile("[ァ-ヺー]")
_COUNTER = re.compile("(?<=[0-9０-９一二三四五六七八九十数])力(?=[月国所年条])")   # 3カ月


def to_hiragana(text):
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in text)


def align(surface, reading):
    """Split a word's reading over its kanji runs, leaving out the kana.

    食べ物 / たべもの -> [(0, 1, "た"), (2, 3, "もの")]
    """
    runs = [(m.start(), m.end(), m.group()) for m in RUNS.finditer(surface)]
    pattern = "".join("(.+?)" if HAS_KANJI.match(r) else re.escape(to_hiragana(r)) for _, _, r in runs)
    match = re.fullmatch(pattern, reading)
    if not match:
        return [(0, len(surface), reading)]
    kanji_runs = [(s, e) for s, e, r in runs if HAS_KANJI.match(r)]
    return [(s, e, g) for (s, e), g in zip(kanji_runs, match.groups())]


class Reader:
    def __init__(self):
        self._tagger = fugashi.Tagger()

    def fix_katakana(self, text):
        """Turn kanji back into katakana where the text reader mixed them up: テ二ス -> テニス.

        Only the letters around them can tell, so 二人, 入口 and ビール工場 stay as they are.
        """
        text = _COUNTER.sub("カ", text)
        runs = [m for m in _MIXED_RUN.finditer(text)
                if _KATAKANA.search(m.group()) and any(c in LOOKALIKES for c in m.group())]
        if not runs:
            return text
        candidate = list(text)
        for m in runs:
            candidate[m.start():m.end()] = [LOOKALIKES.get(c, c) for c in m.group()]
        candidate = "".join(candidate)

        in_word, pos = set(), 0   # places inside a katakana word that the dictionary knows
        for word in self._tagger(candidate):
            start = candidate.index(word.surface, pos)
            pos = start + len(word.surface)
            if len(word.surface) > 1 and not word.is_unk and all(map(_KATAKANA.match, word.surface)):
                in_word.update(range(start, pos))

        fixed = list(text)
        for m in runs:
            for i in range(m.start(), m.end()):
                if text[i] not in LOOKALIKES:
                    continue
                before, after = text[i - 1:i], text[i + 1:i + 2]
                # Names are not in the dictionary, but no kanji comes before ー or a small letter,
                # and one is hardly ever squeezed between two katakana.
                in_name = text[i] != "一" and (after and after in "ーァィゥェォャュョッ"
                                              or _KATAKANA.match(before) and _KATAKANA.match(after))
                if i in in_word or in_name:
                    fixed[i] = candidate[i]
        return "".join(fixed)

    def annotate(self, text):
        """Return [(start, end, hiragana)] for every kanji run in the text."""
        text = self.fix_katakana(text)
        if not HAS_KANJI.search(text):
            return []
        words, pos = [], 0
        for word in self._tagger(text):
            start = text.index(word.surface, pos)
            pos = start + len(word.surface)
            words.append((start, pos, word))
        starts, ends = {s for s, _, _ in words}, {e for _, e, _ in words}

        out, taken = [], []
        for m in _OVERRIDE_RE.finditer(text):
            # Whole words only: not 日本 inside 日本橋.
            if m.start() not in starts or m.end() not in ends:
                continue
            # Not 一人 inside 十一人, which is じゅういちにん.
            if m.group()[0] in "一二" and m.start() and text[m.start() - 1] in "一二三四五六七八九十百千万":
                continue
            taken.append(m.span())
            out += [(m.start() + s, m.start() + e, r) for s, e, r in align(m.group(), OVERRIDES[m.group()])]

        for start, end, word in words:
            kana = getattr(word.feature, "kana", None)
            if not kana or kana == "*" or not HAS_KANJI.search(word.surface):
                continue
            if any(start < e and end > s for s, e in taken):
                continue
            out += [(start + s, start + e, r) for s, e, r in align(word.surface, to_hiragana(kana))]
        return sorted(out)
