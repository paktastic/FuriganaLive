"""User settings, kept in a small JSON file."""
import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

HOME = Path(os.environ.get("FURIGANA_LIVE_HOME") or Path.home() / ".furigana-overlay")

DEFAULT_SHORTCUTS = {"toggle": "Ctrl+Alt+F", "region": "Ctrl+Alt+R", "screen": "Ctrl+Alt+A", "quit": "Ctrl+Alt+Q"}


@dataclass
class Settings:
    size: int = 100                  # percent
    text_color: str = "#ffe278"
    back_color: str = "#121622"
    opacity: int = 85                # percent, of the background behind the furigana
    monitor: str = ""                # monitor name, or "" for the main one
    region: list = field(default_factory=list)   # [monitor name, x, y, width, height], or [] for the whole screen
    interval: int = 150              # milliseconds between looks at the screen
    strictness: int = 1              # 0 shows everything, 1 skips lone kanji (often icons), 2 also skips unsure ones
    gpu: int = 0                    # graphics card number, or -1 for the processor
    shortcuts: dict = field(default_factory=lambda: dict(DEFAULT_SHORTCUTS))

    @classmethod
    def load(cls):
        """Read the file, keeping the default for anything missing or damaged."""
        settings = cls()
        try:
            stored = json.loads((HOME / "settings.json").read_text("utf-8"))
        except (OSError, ValueError):
            return settings
        if not isinstance(stored, dict):
            return settings
        for f in fields(cls):
            value = stored.get(f.name)
            if type(value) is type(getattr(settings, f.name)):
                setattr(settings, f.name, value)
        settings.size = min(250, max(60, settings.size))
        settings.opacity = min(100, max(0, settings.opacity))
        settings.strictness = min(2, max(0, settings.strictness))
        settings.interval = min(2000, max(50, settings.interval))
        settings.shortcuts = {name: value if isinstance(value := settings.shortcuts.get(name), str) else default
                              for name, default in DEFAULT_SHORTCUTS.items()}
        r = settings.region
        if r and not (len(r) == 5 and isinstance(r[0], str) and all(type(n) is int for n in r[1:])):
            settings.region = []
        return settings

    def save(self):
        HOME.mkdir(parents=True, exist_ok=True)
        temporary = HOME / "settings.json.tmp"
        temporary.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), "utf-8")
        temporary.replace(HOME / "settings.json")

    @staticmethod
    def exists():
        return (HOME / "settings.json").exists()
