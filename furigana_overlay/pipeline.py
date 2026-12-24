"""Image in, positioned furigana out."""
import re
from dataclasses import dataclass

import onnxruntime

from .readings import KANJI, Reader


@dataclass
class Label:
    text: str       # hiragana
    surface: str    # the kanji it belongs to
    x: float        # box of the kanji, in image pixels
    y: float
    w: float
    h: float
    vertical: bool


_original_session = onnxruntime.InferenceSession


def _choose_device(gpu):
    """Make RapidOCR run on the given GPU, or on the CPU for None.

    RapidOCR's own use_dml setting passes an option type that onnxruntime
    rejects, and it then falls back to the CPU, so the providers are set here.
    """
    providers = ["CPUExecutionProvider"]
    if gpu is not None:
        providers.insert(0, ("DmlExecutionProvider", {"device_id": gpu}))
    used = []

    def create(*args, **kwargs):
        kwargs["providers"] = providers
        session = _original_session(*args, **kwargs)
        used.append(session.get_providers()[0])
        return session

    import rapidocr.inference_engine.onnxruntime.main as engine
    onnxruntime.InferenceSession = create
    if hasattr(engine, "InferenceSession"):
        engine.InferenceSession = create
    return used


EVERYTHING, BALANCED, STRICT = 0, 1, 2
_MIN_SCORE = {EVERYTHING: 0.0, BALANCED: 0.6, STRICT: 0.9}
_JAPANESE = re.compile(f"[{KANJI}ぁ-ゖァ-ヺ]")
_COUNTED = re.compile(f"[0-9０-９][{KANJI}]")


def is_real_text(text, strictness):
    """Tell a line of Japanese from an icon that looks like a kanji.

    A speaker icon is read as 小 and a grid as 田, often with full confidence,
    so the score cannot tell them apart. Icons do stand alone, though, so a
    line needs a second Japanese character, or a number in front as in 3階.
    """
    if strictness == EVERYTHING or len(_JAPANESE.findall(text)) > 1:
        return True
    return strictness == BALANCED and bool(_COUNTED.search(text))


class Pipeline:
    def __init__(self, gpu=0):
        """gpu is the adapter number, or None to run on the CPU."""
        self._used = _choose_device(gpu)
        from rapidocr import RapidOCR

        self._ocr = RapidOCR(params={
            "Global.log_level": "error",
            "Global.max_side_len": 4000,   # do not shrink large screens
            "Global.use_cls": False,       # screen text is never upside down
            "EngineConfig.onnxruntime.use_dml": gpu is not None,
        })
        self._reader = Reader()

    def providers(self):
        """What the models really run on, for checking that the GPU is used."""
        return sorted(set(self._used))

    def run(self, image, strictness=BALANCED):
        """image is a BGR array. Returns a list of Labels."""
        result = self._ocr(image, return_word_box=True, return_single_char_box=True)
        labels = []
        if result.boxes is None or not len(result.boxes):   # no text: word_results is only a placeholder
            return labels
        for line in result.word_results or ():
            text, boxes, scores = "", [], []
            for chars, score, box in line:
                if box is None:
                    continue
                text += chars
                boxes += [box] * len(chars)
                scores += [score] * len(chars)
            if not boxes or not is_real_text(text, strictness):
                continue
            xs = [p[0] for b in boxes for p in b]
            ys = [p[1] for b in boxes for p in b]
            vertical = len(boxes) > 1 and (max(ys) - min(ys)) > 1.5 * (max(xs) - min(xs))
            for start, end, reading in self._reader.annotate(text):
                if min(scores[start:end]) < _MIN_SCORE[strictness]:
                    continue
                points = [p for b in boxes[start:end] for p in b]
                x0, x1 = min(p[0] for p in points), max(p[0] for p in points)
                y0, y1 = min(p[1] for p in points), max(p[1] for p in points)
                labels.append(Label(reading, text[start:end], x0, y0, x1 - x0, y1 - y0, vertical))
        return labels
