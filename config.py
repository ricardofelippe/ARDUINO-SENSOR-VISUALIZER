"""Application configuration constants.

This module centralizes all configurable parameters (serial port, baud rate,
logging directory, mock mode toggle) in one place. The key design decision is
to keep all configuration as simple module-level constants rather than classes
or functions—this allows other modules to import and use them directly without
overhead, and makes the configuration immediately visible and easy to modify
without touching any application logic.
"""

SERIAL_PORT = '/dev/ttyUSB0'
BAUD_RATE = 9600
USE_MOCK = True
LOG_DIR = 'logs'
