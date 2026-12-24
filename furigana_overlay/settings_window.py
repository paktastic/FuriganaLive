"""The settings window. Every change applies at once."""
import sys
from pathlib import Path

from PySide6.QtCore import QFile, QStandardPaths, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QKeySequenceEdit,
                               QLabel, QPushButton, QSlider, QVBoxLayout, QWidget)

from .settings import Settings

SHORTCUT_LABELS = {"toggle": "Show or hide", "region": "Pick a region", "screen": "Whole screen", "quit": "Quit"}
FILTERS = (("Off: show everything", 0), ("Normal: skip lone kanji", 1), ("Strict: also skip unsure words", 2))
SPEEDS =(("Fast", 100), ("Normal", 150), ("Relaxed", 400), ("Slow, saves power", 1000))


class KeyEdit(QKeySequenceEdit):
    """Shortcut box. The live shortcuts pause while it has focus, so they can be typed into it."""
    focused = Signal(bool)

    def __init__(self, text):
        super().__init__(QKeySequence(text))
        self.setMaximumSequenceLength(1)
        self.setClearButtonEnabled(True)

    def focusInEvent(self, event):
        self.focused.emit(True)
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.focused.emit(False)


class ColorButton(QPushButton):
    changed = Signal(str)

    def __init__(self, color):
        super().__init__()
        self.setFixedWidth(90)
        self.set_color(color)
        self.clicked.connect(self._choose)

    def set_color(self, color):
        self._color = color
        self.setText(color)
        ink = "black" if QColor(color).lightness() > 128 else "white"
        self.setStyleSheet(f"background: {color}; color: {ink}; border: 1px solid gray; padding: 4px; border-radius: 4px")

    def _choose(self):
        color = QColorDialog.getColor(QColor(self._color), self, "Choose a color")
        if color.isValid():
            self.set_color(color.name())
            self.changed.emit(color.name())


class SettingsWindow(QWidget):
    changed = Signal(str)            # name of the setting
    pick_region = Signal()
    whole_screen = Signal()
    editing_shortcut = Signal(bool)
    closed = Signal()

    def __init__(self, settings, icon):
        super().__init__()
        self.setWindowTitle("Furigana Live")
        self.setWindowIcon(icon)
        self._settings = settings
        self._layout = QVBoxLayout(self)
        self._body = None
        self._build()

    def _build(self):
        if self._body:
            self._layout.removeWidget(self._body)
            self._body.deleteLater()
        s = self._settings
        self._body = QWidget()
        column = QVBoxLayout(self._body)
        column.setContentsMargins(0, 0, 0, 0)

        look = QFormLayout()
        look.addRow("Furigana size", self._slider("size", 60, 250))
        look.addRow("Text color", self._color("text_color"))
        look.addRow("Background color", self._color("back_color"))
        look.addRow("Background strength", self._slider("opacity", 0, 100))
        column.addWidget(self._group("Appearance", look))

        reading = QFormLayout()
        monitors = [("Main monitor", "")]
        for number, screen in enumerate(QGuiApplication.screens(), 1):
            size = screen.size() * screen.devicePixelRatio()
            monitors.append((f"Monitor {number} ({size.width()} x {size.height()})", screen.name()))
        reading.addRow("Monitor", self._combo("monitor", monitors))
        buttons = QHBoxLayout()
        for text, signal in (("Pick a region...", self.pick_region), ("Use whole screen", self.whole_screen)):
            button = QPushButton(text)
            button.clicked.connect(lambda _checked=False, emit=signal.emit: emit())
            buttons.addWidget(button)
        reading.addRow("Area to read", buttons)
        reading.addRow("Icon filter", self._combo("strictness", FILTERS))
        reading.addRow("Speed", self._combo("interval", SPEEDS))
        reading.addRow("Run on", self._combo("gpu", (("Graphics card 1", 0), ("Graphics card 2", 1), ("Processor only", -1))))
        column.addWidget(self._group("Reading", reading))

        keys = QFormLayout()
        for name, label in SHORTCUT_LABELS.items():
            edit = KeyEdit(s.shortcuts[name])
            edit.focused.connect(self.editing_shortcut)
            edit.keySequenceChanged.connect(lambda sequence, key=name: self._set_shortcut(key, sequence))
            keys.addRow(label, edit)
        self._shortcut_note = QLabel()
        self._shortcut_note.setWordWrap(True)
        self._shortcut_note.setStyleSheet("color: #d9534f")
        self._shortcut_note.hide()
        keys.addRow(self._shortcut_note)
        column.addWidget(self._group("Shortcuts", keys))

        if getattr(sys, "frozen", False):   # only the packaged app has an exe to link to
            windows = QVBoxLayout()
            windows.addWidget(self._link_box("Show in the Start menu", QStandardPaths.ApplicationsLocation, ""))
            windows.addWidget(self._link_box("Start with Windows", QStandardPaths.ApplicationsLocation, "Startup"))
            column.addWidget(self._group("Windows", windows))

        bottom = QHBoxLayout()
        reset = QPushButton("Restore defaults")
        reset.clicked.connect(self._reset)
        leave = QPushButton("Quit Furigana Live")
        leave.clicked.connect(self.close)
        minimize = QPushButton("Minimize")
        minimize.clicked.connect(self.showMinimized)
        bottom.addWidget(reset)
        bottom.addStretch()
        bottom.addWidget(leave)
        bottom.addWidget(minimize)
        column.addLayout(bottom)
        self._layout.addWidget(self._body)
        minimize.setFocus()

    def closeEvent(self, event):
        """This window is the app's taskbar button, so closing it closes the app."""
        event.accept()
        self.closed.emit()

    @staticmethod
    def _group(title, layout):
        group = QGroupBox(title)
        group.setLayout(layout)
        return group

    def _set(self, name, value):
        if getattr(self._settings, name) != value:
            setattr(self._settings, name, value)
            self.changed.emit(name)

    def _slider(self, name, low, high):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        slider, number = QSlider(Qt.Horizontal), QLabel()
        slider.setObjectName(name)
        slider.setRange(low, high)
        slider.setMinimumWidth(200)
        number.setFixedWidth(42)
        slider.valueChanged.connect(lambda value: (number.setText(f"{value}%"), self._set(name, value)))
        slider.setValue(getattr(self._settings, name))
        number.setText(f"{slider.value()}%")
        layout.addWidget(slider)
        layout.addWidget(number)
        return row

    def _color(self, name):
        button = ColorButton(getattr(self._settings, name))
        button.changed.connect(lambda color: self._set(name, color))
        return button

    def _combo(self, name, choices):
        combo = QComboBox()
        combo.setObjectName(name)
        for text, value in choices:
            combo.addItem(text, value)
        current = getattr(self._settings, name)
        combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.activated.connect(lambda index: self._set(name, combo.itemData(index)))
        return combo

    def _set_shortcut(self, name, sequence):
        self._settings.shortcuts[name] = sequence.toString(QKeySequence.PortableText)
        self.changed.emit("shortcuts")

    def show_shortcut_problems(self, names):
        self._shortcut_note.setText(
            "Not working: " + ", ".join(SHORTCUT_LABELS[n] for n in names)
            + ". Another program uses that shortcut, or it needs Ctrl, Alt or the Windows key.")
        self._shortcut_note.setVisible(bool(names))

    def _link_box(self, text, location, subfolder):
        link = Path(QStandardPaths.writableLocation(location)) / subfolder / "Furigana Live.lnk"
        box = QCheckBox(text)
        box.setChecked(link.exists())

        def change(on):
            link.unlink(missing_ok=True)
            if on:
                QFile.link(sys.executable, str(link))
        box.toggled.connect(change)
        return box

    def _reset(self):
        fresh = Settings()
        for name, value in vars(fresh).items():
            setattr(self._settings, name, value)
        self._build()
        self.changed.emit("all")
