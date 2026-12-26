"""Real Arduino sensor reader using pyserial."""

from config import SERIAL_PORT, BAUD_RATE
import serial


class SerialReader:
    """Reads CSV sensor data lines from an Arduino via USB serial.

    Exposes the same minimal interface as ``MockSerial``
    (``__init__()``, ``readline()``, ``close()``).
    Each call to ``readline()`` returns one CSV line as bytes::

        b\"timestamp_ms,temperature_c,humidity_pct,lux\\n\"
    """

    def __init__(self):
        try:
            self._port = serial.Serial(SERIAL_PORT, BAUD_RATE)
        except serial.SerialException as exc:
            raise RuntimeError(
                f"Could not open serial port '{SERIAL_PORT}': {exc}. "
                f"Check that the device is connected or update SERIAL_PORT in config.py."
            )

    def readline(self) -> bytes:
        """Return one sensor line as bytes."""
        return self._port.readline()

    def close(self) -> None:
        self._port.close()
