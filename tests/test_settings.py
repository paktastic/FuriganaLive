import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from furigana_overlay import settings
from furigana_overlay.hotkeys import parse
from furigana_overlay.settings import DEFAULT_SHORTCUTS, Settings


class SettingsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        patch = mock.patch.object(settings, "HOME", self.home)
        patch.start()
        self.addCleanup(patch.stop)

    def write(self, value):
        (self.home / "settings.json").write_text(value if isinstance(value, str) else json.dumps(value), "utf-8")

    def test_round_trip(self):
        s = Settings(size=140, region=["DISPLAY1", 1, 2, 300, 200], gpu=-1)
        s.shortcuts["quit"] = "Ctrl+Alt+X"
        s.save()
        self.assertEqual(Settings.load(), s)

    def test_missing_or_damaged_file_gives_defaults(self):
        self.assertEqual(Settings.load(), Settings())
        for bad in ("{oops", "[]", "null"):
            self.write(bad)
            self.assertEqual(Settings.load(), Settings())

    def test_bad_values_are_ignored_or_limited(self):
        self.write({"size": 9999, "gpu": "x", "region": [1, 2], "shortcuts": {"toggle": 5}, "unknown": 1})
        s = Settings.load()
        self.assertEqual((s.size, s.gpu, s.region, s.shortcuts), (250, 0, [], DEFAULT_SHORTCUTS))


class ShortcutTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse("Ctrl+Alt+F"), (3, ord("F")))
        self.assertEqual(parse("Ctrl+Shift+5"), (6, ord("5")))
        self.assertEqual(parse("F9"), (0, 0x78))

    def test_typing_keys_are_refused(self):
        for text in ("F", "Shift+F", "", "Ctrl+K, Ctrl+B"):
            self.assertIsNone(parse(text), text)


if __name__ == "__main__":
    unittest.main()
