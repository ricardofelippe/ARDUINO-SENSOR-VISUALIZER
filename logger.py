"""Persistent logging of streaming sensor data to CSV files.

This module handles recording of sensor readings (temperature, humidity, light)
transmitted in real-time to CSV files. The key design decision is to implement
logging as a callback-driven model triggered from the Flask stream handler:
when a client connects, a new timestamped CSV file is created; each reading
is queued by log() (which never blocks); and a dedicated background worker thread
handles all file I/O operations, writing rows and closing files. This design
keeps the main SSE streaming loop unblocked and responsive, delegating expensive
I/O to a separate thread while ensuring thread-safety through a lock and queue.
Rows are dropped if the queue fills up, never slowing down the data stream.
"""

import atexit
import csv
import logging
import os
import queue
import threading
from datetime import datetime

from config import LOG_DIR

log = logging.getLogger(__name__)

FIELDS = ("timestamp_ms", "temperature_c", "humidity_pct", "lux")

# Maximum number of rows waiting to be written; beyond this, rows are dropped
# so the SSE stream is never slowed down by a stalled disk.
MAX_PENDING_ROWS = 1000

_OPEN, _ROW, _CLOSE, _STOP = "open", "row", "close", "stop"


class Logger:
    """Persists streamed sensor readings to CSV files.

    A new file named ``YYYYMMDD_HHMMSS.csv`` is created inside ``log_dir``
    when the first browser connects and closed when the last one
    disconnects. Readings are only written while at least one browser is
    connected.

    All file I/O happens on a single background thread; ``log()`` just
    enqueues the row, so it never blocks or raises into the streaming code.
    """

    def __init__(self, log_dir=LOG_DIR):
        self._log_dir = log_dir
        self._clients = 0
        self._lock = threading.Lock()
        self._queue = queue.Queue()  # unbounded: control commands never block
        self._closed = False
        self._file = None  # only touched by the writer thread
        self._writer = None  # only touched by the writer thread
        self._thread = threading.Thread(
            target=self._run, name="csv-logger", daemon=True
        )
        self._thread.start()
        atexit.register(self.close)

    # ------------------------------------------------------------------
    # Public API (called from request threads; never does file I/O)
    # ------------------------------------------------------------------
    def client_connected(self):
        with self._lock:
            if self._closed:
                return
            self._clients += 1
            if self._clients == 1:
                self._queue.put((_OPEN, None))

    def client_disconnected(self):
        with self._lock:
            if self._clients == 0:
                return
            self._clients -= 1
            if self._clients == 0 and not self._closed:
                self._queue.put((_CLOSE, None))

    def log(self, payload):
        """Queue one reading (dict with the ``FIELDS`` keys). Non-blocking."""
        try:
            row = [payload.get(f) for f in FIELDS]
            with self._lock:
                if self._clients == 0 or self._closed:
                    return
                if self._queue.qsize() >= MAX_PENDING_ROWS:
                    log.warning("CSV log queue full; dropping reading")
                    return
                self._queue.put((_ROW, row))
        except Exception:  # logging must never break the stream
            log.exception("Failed to enqueue reading")

    def close(self, timeout=5.0):
        """Flush pending rows, close the current file and stop the thread."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._clients = 0
            self._queue.put((_STOP, None))
        self._thread.join(timeout)

    # ------------------------------------------------------------------
    # Writer thread
    # ------------------------------------------------------------------
    def _run(self):
        while True:
            cmd, data = self._queue.get()
            if cmd == _STOP:
                self._close_file()
                return
            try:
                if cmd == _OPEN:
                    self._open_file()
                elif cmd == _ROW:
                    self._write_row(data)
                elif cmd == _CLOSE:
                    self._close_file()
            except (OSError, ValueError):
                log.exception("CSV logging error; file closed")
                self._close_file()
            except Exception:
                log.exception("Unexpected CSV logger error")

    def _open_file(self):
        self._close_file()
        os.makedirs(self._log_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix = 0
        while True:
            name = f"{stamp}.csv" if suffix == 0 else f"{stamp}_{suffix}.csv"
            path = os.path.join(self._log_dir, name)
            try:
                # "x" fails instead of overwriting an existing file
                self._file = open(path, "x", newline="", encoding="utf-8")
                break
            except FileExistsError:
                suffix += 1
        self._writer = csv.writer(self._file)
        self._writer.writerow(FIELDS)
        self._file.flush()
        log.info("Logging readings to %s", path)

    def _write_row(self, row):
        if self._file is None:
            return
        self._writer.writerow(row)
        self._file.flush()

    def _close_file(self):
        f, self._file, self._writer = self._file, None, None
        if f is not None:
            try:
                f.flush()
            except (OSError, ValueError):
                pass
            try:
                f.close()
            except OSError:
                log.exception("Error closing CSV file")
