import threading
import time

import psutil


def rss_mb() -> float:
    return psutil.Process().memory_info().rss / 1024 ** 2


class MemorySampler:
    """Samples this process's RSS in a background thread to capture the true peak."""

    def __init__(self, interval: float = 0.05):
        self.interval, self.start_mb, self.peak_mb = interval, 0.0, 0.0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            self.peak_mb = max(self.peak_mb, rss_mb())
            time.sleep(self.interval)

    def __enter__(self):
        self.start_mb = self.peak_mb = rss_mb()
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join()
        self.peak_mb = max(self.peak_mb, rss_mb())
