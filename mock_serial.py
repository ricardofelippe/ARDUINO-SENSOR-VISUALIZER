"""Mock Arduino sensor stream for development and testing.

This module provides a MockSerial class that simulates realistic sensor data
without requiring actual hardware or pyserial dependency. The key design decision
is to implement the exact same minimal interface as a real pyserial Serial object
(init, readline, close)—this enables seamless swapping between real and mock
implementations via the USE_MOCK config flag, allowing developers to test the
entire web UI and logging pipeline without an Arduino connected. The mock data
itself uses realistic patterns: temperature does a random walk, humidity inversely
correlates with temperature, and light follows a sinusoidal diurnal pattern with
occasional spikes, making the visualizations appear natural and representative."""

import math
import random
import time

from config import BAUD_RATE


class MockSerial:
    """Mock serial port that emulates an Arduino sensor stream.

    Exposes the same minimal interface as a pyserial ``Serial`` object
    (``readline()``, ``close()``) without importing or depending on
    ``pyserial``.  Each call to ``readline()`` returns one CSV line as
    bytes::

        b\"timestamp_ms,temperature_c,humidity_pct,lux\\n\"

    Behaviour
    ---------
    * **timestamp_ms** — starts at 0, increases by 1000 each call.
    * **temperature_c** — random walk starting at 23 °C (±0.3 °C per
      step), clamped to [18, 30].
    * **humidity_pct** — approximately inversely proportional to the
      current temperature, mapped into [40, 80] ± small noise.
    * **lux** — sinusoidal base (≈60-step period) with occasional random
      positive spikes.
    """

    def __init__(self, baudrate=BAUD_RATE):
        # Interface compatibility only; ``baudrate`` is not used by the mock.
        _ = baudrate
        self._ts = 0
        self._temp = 23.0
        self._phase = 0.0

    def readline(self) -> bytes:
        time.sleep(1)
        self._ts += 1000

        # -- temperature: random walk ±0.3 °C, clamped [18, 30] --
        delta = random.uniform(-0.3, 0.3)
        self._temp = max(18.0, min(30.0, self._temp + delta))
        temp = round(self._temp, 1)

        # -- humidity: inverse mapping of temperature into [40, 80] --
        h_base = 80.0 - ((temp - 18.0) / (30.0 - 18.0)) * 40.0
        humidity = round(max(40.0, min(80.0, h_base + random.uniform(-2.0, 2.0))), 1)

        # -- lux: sinusoidal base + random spikes --
        self._phase += 2 * math.pi / 60
        lux_base = 500.0 + 300.0 * math.sin(self._phase)
        spike = random.uniform(0, 200) if random.random() < 0.1 else 0
        lux = round(max(0.0, lux_base + spike), 0)

        line = f"{self._ts},{temp},{humidity},{int(lux)}\n"
        return line.encode("ascii")

    def close(self) -> None:
        pass
