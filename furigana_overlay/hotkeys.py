"""System-wide keyboard shortcuts."""
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, Qt, QTimer
from PySide6.QtGui import QKeySequence

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
MODIFIERS = {Qt.AltModifier: 1, Qt.ControlModifier: 2, Qt.ShiftModifier: 4, Qt.MetaModifier: 8}
NAMED_KEYS = {Qt.Key_Space: 0x20, Qt.Key_PageUp: 0x21, Qt.Key_PageDown: 0x22, Qt.Key_End: 0x23, Qt.Key_Home: 0x24,
              Qt.Key_Left: 0x25, Qt.Key_Up: 0x26, Qt.Key_Right: 0x27, Qt.Key_Down: 0x28,
              Qt.Key_Insert: 0x2D, Qt.Key_Delete: 0x2E}

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]


def parse(text):
    """'Ctrl+Alt+F' -> (modifier bits, Windows key code), or None if it cannot be a shortcut."""
    sequence = QKeySequence(text)
    if sequence.count() != 1:
        return None
    combination = sequence[0]
    key = combination.key()
    bits = sum(bit for modifier, bit in MODIFIERS.items() if combination.keyboardModifiers() & modifier)
    if Qt.Key_F1 <= key <= Qt.Key_F24:
        return bits, 0x70 + int(key) - int(Qt.Key_F1)
    # A plain or shifted letter would block normal typing everywhere.
    if not bits & ~4:
        return None
    if Qt.Key_A <= key <= Qt.Key_Z or Qt.Key_0 <= key <= Qt.Key_9:
        return bits, int(key)
    return (bits, NAMED_KEYS[key]) if key in NAMED_KEYS else None


class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self, actions):
        """actions maps a shortcut name to the function it runs."""
        super().__init__()
        self._actions = list(actions.items())
        self._registered = []

    def register(self, shortcuts):
        """Replace all shortcuts. Returns the names of those that could not be set."""
        self.clear()
        failed = []
        for number, (name, _) in enumerate(self._actions, 1):
            if not shortcuts[name]:   # left empty on purpose
                continue
            parsed = parse(shortcuts[name])
            if parsed and user32.RegisterHotKey(None, number, parsed[0] | MOD_NOREPEAT, parsed[1]):
                self._registered.append(number)
            else:
                failed.append(name)
        return failed

    def clear(self):
        for number in self._registered:
            user32.UnregisterHotKey(None, number)
        self._registered = []

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and 1 <= msg.wParam <= len(self._actions):
                QTimer.singleShot(0, self._actions[msg.wParam - 1][1])
        return False, 0
