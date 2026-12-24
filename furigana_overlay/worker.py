"""Background thread that watches the screen and reads it."""
import threading
import traceback

import numpy as np
from PySide6.QtCore import QObject, Signal


class Worker(QObject):
    """Captures the watched area and reads it again whenever it changes."""
    labels = Signal(object, int)   # list of Labels, id of the area they belong to
    ready = Signal(str)            # a note for the user, usually empty
    failed = Signal(str)

    def __init__(self, gpu, interval, strictness):
        """gpu is a graphics card number, or -1 for the processor. interval is in seconds."""
        super().__init__()
        self._gpu, self.interval, self.strictness = gpu, interval, strictness
        self._lock = threading.Lock()
        self._wake, self._stop = threading.Event(), threading.Event()
        self._area, self._area_id, self._active = None, 0, False
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._thread.start()

    def watch(self, area, area_id, active):
        """area is (left, top, width, height) in physical screen pixels."""
        with self._lock:
            self._area, self._area_id, self._active = area, area_id, active
        self._wake.set()

    def stop(self):
        self._stop.set()
        self._wake.set()
        self._thread.join(3)

    def is_running(self):
        return self._thread.is_alive()

    def _run(self):
        try:
            import mss
            pipeline, note = self._load()
            self.ready.emit(note)
            with mss.MSS() as screen:
                self._loop(screen, pipeline)
        except Exception as error:
            traceback.print_exc()
            self.failed.emit(str(error))

    def _load(self):
        from .pipeline import Pipeline
        if self._gpu >= 0:
            try:
                pipeline = Pipeline(self._gpu)
                pipeline.run(np.full((64, 256, 3), 255, np.uint8))
                return pipeline, ""
            except Exception:
                traceback.print_exc()
                return Pipeline(None), "That graphics card could not be used, so reading runs on the processor."
        return Pipeline(None), ""

    def _loop(self, screen, pipeline):
        previous, previous_id = None, None
        while not self._stop.is_set():
            with self._lock:
                area, area_id, active = self._area, self._area_id, self._active
            if active and area:
                left, top, width, height = area
                shot = screen.grab({"left": left, "top": top, "width": width, "height": height})
                frame = np.frombuffer(shot.bgra, np.uint8).reshape(shot.height, shot.width, 4)[:, :, :3]
                sample = frame[::3, ::3].astype(np.int16)
                if previous_id != area_id or np.count_nonzero(np.abs(sample - previous).max(axis=2) > 24) > 15:
                    self.labels.emit(pipeline.run(np.ascontiguousarray(frame), self.strictness), area_id)
                    previous, previous_id = sample, area_id
            self._wake.wait(self.interval if active else None)
            self._wake.clear()
