"""Furigana Live: ties the screen reader, the overlay, the tray icon and the settings together."""
import argparse
import json
import sys
import zlib

from PySide6.QtCore import QObject, QPoint, QRect, QTimer
from PySide6.QtGui import QAction, QCursor, QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from furigana_overlay import settings as settings_file
from furigana_overlay.hotkeys import Hotkeys
from furigana_overlay.overlay import Overlay, RegionPicker, make_icon
from furigana_overlay.settings import Settings
from furigana_overlay.settings_window import SHORTCUT_LABELS, SettingsWindow
from furigana_overlay.worker import Worker


class App(QObject):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self._visible, self._area, self._area_id, self._picker = True, None, 0, None
        self._save_timer = QTimer(self, singleShot=True, interval=400)
        self._save_timer.timeout.connect(settings.save)

        icon = make_icon()
        self.overlay = Overlay(settings)
        self.window = SettingsWindow(settings, icon)
        self.window.changed.connect(self.apply)
        self.window.pick_region.connect(self.pick_region)
        self.window.whole_screen.connect(lambda: self._read_screen(self._chosen_screen()))
        self.window.editing_shortcut.connect(self._on_editing_shortcut)
        self.window.closed.connect(lambda: QTimer.singleShot(0, self.quit))

        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("Furigana Live")
        self.tray.activated.connect(
            lambda reason: self.open_settings() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        actions = {"toggle": self.toggle, "region": self.pick_region, "screen": self.whole_screen, "quit": self.quit}
        self._menu = QMenu()
        self._menu_items = {}
        self._menu.addAction("Settings...").triggered.connect(lambda: self.open_settings())
        self._menu.addSeparator()
        for name, action in actions.items():
            item = QAction(self._menu)
            item.triggered.connect(lambda _checked=False, run=action: run())
            self._menu.addAction(item)
            self._menu_items[name] = item
        self.tray.setContextMenu(self._menu)
        self.tray.show()

        self.hotkeys = Hotkeys(actions)
        QApplication.instance().installNativeEventFilter(self.hotkeys)
        self._register_shortcuts()

        self.worker = None
        self._restore_area()
        self.overlay.show()
        self.overlay.exclude_from_capture()
        self._start_worker()

    # Settings

    def open_settings(self):
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def apply(self, name):
        """Put a changed setting into effect and save it shortly after."""
        self._save_timer.start()
        everything = name == "all"
        if name in ("size", "text_color", "back_color", "opacity") or everything:
            self.overlay.update()
        if name == "interval" or everything:
            self.worker.interval = self.settings.interval / 1000
        if name == "strictness" or everything:
            self.worker.strictness = self.settings.strictness
            self._read_again()
        if name == "shortcuts" or everything:
            self._register_shortcuts()
        if name == "monitor" or everything:
            self._read_screen(self._chosen_screen())
        if name == "gpu" or everything:
            self._start_worker()

    def _register_shortcuts(self):
        self.shortcut_problems = self.hotkeys.register(self.settings.shortcuts)
        self.window.show_shortcut_problems(self.shortcut_problems)
        for name, item in self._menu_items.items():
            item.setText(f"{SHORTCUT_LABELS[name]}\t{self.settings.shortcuts[name]}")

    def _on_editing_shortcut(self, editing):
        if editing:
            self.hotkeys.clear()
        else:
            self._register_shortcuts()

    # What to read

    def _find_screen(self, name):
        return next((s for s in QGuiApplication.screens() if s.name() == name), None)

    def _chosen_screen(self):
        return self._find_screen(self.settings.monitor) or QGuiApplication.primaryScreen()

    def _restore_area(self):
        if self.settings.region:
            screen, rect = self._find_screen(self.settings.region[0]), QRect(*self.settings.region[1:])
            if screen and QRect(QPoint(0, 0), screen.geometry().size()).contains(rect):
                return self._watch(screen, rect)
        self._watch(self._chosen_screen(), None)

    def _watch(self, screen, region):
        self._area_id += 1
        ratio, origin = screen.devicePixelRatio(), screen.geometry().topLeft()
        rect = region or QRect(QPoint(0, 0), screen.geometry().size())
        self._area = (origin.x() + round(rect.x() * ratio), origin.y() + round(rect.y() * ratio),
                      round(rect.width() * ratio), round(rect.height() * ratio))
        self.overlay.place(screen, region)
        if self.worker:
            self.worker.watch(self._area, self._area_id, self._visible)

    def _read_screen(self, screen):
        self._show()
        self.settings.region = []
        self._save_timer.start()
        self._watch(screen, None)

    def whole_screen(self):
        """Read the monitor the mouse is on."""
        self._read_screen(QGuiApplication.screenAt(QCursor.pos()) or self._chosen_screen())

    def pick_region(self):
        self._picker = RegionPicker(QGuiApplication.screenAt(QCursor.pos()) or self._chosen_screen())
        self._picker.picked.connect(self._on_region)
        self._picker.show()
        self._picker.activateWindow()

    def _on_region(self, screen, rect):
        self._show()
        self.settings.region = [screen.name(), rect.x(), rect.y(), rect.width(), rect.height()]
        self._save_timer.start()
        self._watch(screen, rect)

    # Reading

    def _start_worker(self):
        if self.worker:
            self.worker.blockSignals(True)
            self.worker.stop()
        self.overlay.message("Loading the furigana reader...")
        self.worker = Worker(self.settings.gpu, self.settings.interval / 1000, self.settings.strictness)
        self.worker.labels.connect(self._on_labels)
        self.worker.ready.connect(self._on_ready)
        self.worker.failed.connect(self._on_failed)
        self.worker.watch(self._area, self._area_id, self._visible)
        self.worker.start()

    def _on_ready(self, note):
        shortcuts = [f"{self.settings.shortcuts[name]} {label.lower()}" for name, label in SHORTCUT_LABELS.items()
                     if self.settings.shortcuts[name] and name not in self.shortcut_problems]
        lines = ["  ·  ".join(shortcuts), "Settings and Quit: the ふ button on the taskbar"]
        if self.shortcut_problems:
            lines.append("Some shortcuts are used by another program. You can change them in Settings.")
        if note:
            lines.append(note)
        self.overlay.message("\n".join(line for line in lines if line), 6)

    def _on_failed(self, error):
        self.overlay.message(f"Furigana Live stopped reading: {error}\nDetails are in {settings_file.HOME / 'log.txt'}")

    def _on_labels(self, labels, area_id):
        if area_id == self._area_id and self._visible:
            self.overlay.set_labels(labels)

    def _show(self):
        self._visible = True
        self.overlay.show()
        self.overlay.exclude_from_capture()

    def toggle(self):
        if self._visible:
            self._visible = False
            self.overlay.hide()
            self.overlay.set_labels([])
        else:
            self._show()
        self._read_again()

    def _read_again(self):
        """Read the same area afresh even though the picture has not changed."""
        self._area_id += 1
        self.worker.watch(self._area, self._area_id, self._visible)

    def quit(self):
        self.settings.save()
        self.hotkeys.clear()
        self.tray.hide()
        self.window.hide()
        self.overlay.hide()
        self.worker.stop()
        QApplication.quit()


def log_to_file():
    """The packaged app has no console, so errors go to a file."""
    settings_file.HOME.mkdir(parents=True, exist_ok=True)
    sys.stdout = sys.stderr = open(settings_file.HOME / "log.txt", "w", encoding="utf-8", buffering=1)


def self_test(image_path, output_path):
    """Read one image and write the result as JSON. The build uses this to check the packaged app."""
    import numpy as np
    from PIL import Image
    from furigana_overlay.pipeline import Pipeline
    image = np.ascontiguousarray(np.array(Image.open(image_path).convert("RGB"))[:, :, ::-1])
    pipeline = Pipeline(0)
    found = [[label.surface, label.text] for label in pipeline.run(image)]
    result = {"providers": pipeline.providers(), "labels": found}
    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False)


def main():
    if sys.stdout is None or sys.stderr is None:
        log_to_file()
    parser = argparse.ArgumentParser(prog="FuriganaLive", description="Shows furigana over kanji on the screen.")
    parser.add_argument("--self-test", nargs=2, metavar=("IMAGE", "OUTPUT"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.self_test:
        return self_test(*args.self_test)

    qt = QApplication(sys.argv[:1])
    qt.setApplicationName("Furigana Live")
    qt.setQuitOnLastWindowClosed(False)

    # Starting it a second time opens the settings of the one already running.
    channel = "FuriganaLive-" + str(zlib.crc32(str(settings_file.HOME).lower().encode()))
    socket = QLocalSocket()
    socket.connectToServer(channel)
    if socket.waitForConnected(300):
        return 0
    server = QLocalServer()
    server.listen(channel)

    first_run = not Settings.exists()
    app = App(Settings.load())
    server.newConnection.connect(lambda: (server.nextPendingConnection().close(), app.open_settings()))
    if first_run:
        app.settings.save()
        app.open_settings()
    else:
        app.window.showMinimized()   # only the taskbar button
    return qt.exec()


if __name__ == "__main__":
    sys.exit(main())
