"""What is drawn on the screen: the furigana window, the region picker, the icon."""
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

FONT = "Yu Gothic UI"
WDA_EXCLUDEFROMCAPTURE = 0x11

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]


class Overlay(QWidget):
    """Transparent, click-through window that covers one monitor."""

    def __init__(self, settings):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._settings = settings
        self._labels, self._region, self._message = [], None, ""
        self._offset, self._ratio = (0, 0), 1.0
        self._message_timer = QTimer(self, singleShot=True)
        self._message_timer.timeout.connect(lambda: self.message(""))

    def exclude_from_capture(self):
        """Keep the app from reading its own furigana."""
        return bool(user32.SetWindowDisplayAffinity(int(self.winId()), WDA_EXCLUDEFROMCAPTURE))

    def place(self, screen, region):
        """region is a QRect inside the screen in logical pixels, or None for all of it."""
        self._ratio = screen.devicePixelRatio()
        self._region = region
        self._offset = (region.x(), region.y()) if region else (0, 0)
        self._labels = []
        self.setGeometry(screen.geometry())
        self.update()

    def set_labels(self, labels):
        self._labels = labels
        self.update()

    def message(self, text, seconds=0):
        self._message = text
        self._message_timer.stop()
        if seconds:
            self._message_timer.start(int(seconds * 1000))
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if self._region:
            painter.setPen(QColor(90, 170, 255, 170))
            painter.drawRect(self._region)
        self.draw_labels(painter)
        if self._message:
            self._draw_message(painter)

    def draw_labels(self, painter):
        used = []
        scale = self._settings.size / 100
        text_color, back_color = QColor(self._settings.text_color), QColor(self._settings.back_color)
        back_color.setAlphaF(self._settings.opacity / 100)
        for label in self._labels:
            x = label.x / self._ratio + self._offset[0]
            y = label.y / self._ratio + self._offset[1]
            w, h = label.w / self._ratio, label.h / self._ratio
            font = QFont(FONT)
            font.setBold(True)
            if label.vertical:
                size = max(8.0, min(w * 0.42, h / len(label.text) * 1.1) * scale)
                font.setPixelSize(round(size))
                step = size * 1.02
                box = QRectF(x + w, y + h / 2 - step * len(label.text) / 2, size + 3, step * len(label.text))
                cells = [(QRectF(box.x(), box.y() + i * step, box.width(), step), c) for i, c in enumerate(label.text)]
            else:
                size = max(9.0, h * 0.42 * scale)
                font.setPixelSize(round(size))
                width = QFontMetricsF(font).horizontalAdvance(label.text) + 4
                if width > w * 1.3:   # long reading over narrow kanji
                    size = max(8.0, size * w * 1.3 / width)
                    font.setPixelSize(round(size))
                    width = QFontMetricsF(font).horizontalAdvance(label.text) + 4
                box = QRectF(x + w / 2 - width / 2, y - size * 1.15, width, size * 1.2)
                if box.top() < 0:     # no room above: go below
                    box.moveTop(y + h)
                for other in used:    # keep neighbours on the same line apart
                    if box.intersects(other) and other.center().x() <= box.center().x():
                        box.moveLeft(other.right() + 1)
                cells = [(box, label.text)]
            used.append(box)
            painter.setPen(Qt.NoPen)
            painter.setBrush(back_color)
            painter.drawRoundedRect(box, 3, 3)
            painter.setPen(text_color)
            painter.setFont(font)
            for rect, text in cells:
                painter.drawText(rect, Qt.AlignCenter, text)

    def _draw_message(self, painter):
        font = QFont(FONT)
        font.setPixelSize(16)
        painter.setFont(font)
        size = painter.boundingRect(QRectF(0, 0, 1200, 300), Qt.AlignCenter, self._message)
        box = QRectF(0, 0, size.width() + 40, size.height() + 24)
        box.moveCenter(QPoint(self.width() // 2, 0))
        box.moveTop(40)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(18, 22, 34, 235))
        painter.drawRoundedRect(box, 10, 10)
        painter.setPen(QColor("white"))
        painter.drawText(box, Qt.AlignCenter, self._message)


class RegionPicker(QWidget):
    """Dims one monitor and lets the user drag a rectangle on it."""
    picked = Signal(object, QRect)

    def __init__(self, screen):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setCursor(Qt.CrossCursor)
        self._screen, self._start, self._rect = screen, None, QRect()
        self.setGeometry(screen.geometry())

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 110))
        painter.setPen(QColor("white"))
        painter.drawText(self.rect(), Qt.AlignHCenter | Qt.AlignTop, "\nDrag over the area to read. Esc cancels.")
        if not self._rect.isNull():
            painter.setCompositionMode(QPainter.CompositionMode_Source)
            painter.fillRect(self._rect, QColor(0, 0, 0, 1))
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            painter.setPen(QColor(90, 170, 255))
            painter.drawRect(self._rect)

    def mousePressEvent(self, event):
        self._start = event.position().toPoint()

    def mouseMoveEvent(self, event):
        if self._start is not None:
            self._rect = QRect(self._start, event.position().toPoint()).normalized().intersected(self.rect())
            self.update()

    def mouseReleaseEvent(self, _event):
        rect = self._rect
        self.close()
        if rect.width() > 20 and rect.height() > 15:
            self.picked.emit(self._screen, rect)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


def make_icon():
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor(18, 22, 34))
    painter.drawRoundedRect(0, 0, 63, 63, 12, 12)
    font = QFont(FONT)
    font.setBold(True)
    font.setPixelSize(44)
    painter.setFont(font)
    painter.setPen(QColor(255, 226, 120))
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "ふ")
    painter.end()
    return QIcon(pixmap)
