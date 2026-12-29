# serial_plotter

A real-time sensor data visualization dashboard built with Flask and Server-Sent Events (SSE). Streams temperature, humidity, and light intensity readings from an Arduino or mock sensor directly to a web browser with live charts and persistent CSV logging.

## Project Description

**serial_plotter** is a web-based data acquisition and visualization tool designed for monitoring environmental sensors connected via serial port. It provides an interactive dashboard displaying real-time sensor readings (temperature in °C, humidity in %, and light level in lux) with automatic data logging to CSV files for later analysis. The application supports both live Arduino hardware connections and a realistic mock sensor for development and testing.

## Requirements

- **Python 3.7** or higher
- **pip** package manager

Install project dependencies:

```bash
pip install -r requirements.txt
```

The main dependencies include:
- `flask` — Web server and routing
- `pyserial` — Serial port communication (for real hardware)

## Running the Application

1. Start the Flask development server:

```bash
python app.py
```

You should see output similar to:
```
 * Serving Flask app 'app'
 * Debug mode: on
 * Running on http://0.0.0.0:5000
```

2. Open your web browser and navigate to:

```
http://localhost:5000
```

The dashboard will display live sensor readings with real-time charts updating every second. Data is automatically logged to CSV files in the `logs/` directory.

## Switching to Real Hardware

To use an actual Arduino sensor instead of the mock simulator:

1. Connect your Arduino via USB to your computer
2. Identify the serial port (e.g., `/dev/ttyUSB0` on Linux, `COM3` on Windows)
3. Edit `config.py` and change:

```python
USE_MOCK = False                    # Disable mock mode
SERIAL_PORT = '/dev/ttyUSB0'        # Update to your serial port
BAUD_RATE = 9600                    # Match your Arduino's baud rate (if different)
```

4. Restart the application with `python app.py`

The Arduino must send CSV-formatted data lines with the structure:
```
timestamp_ms,temperature_c,humidity_pct,lux
```

For example:
```
1000,23.5,65.3,520
2000,23.4,65.5,540
```

## Logs Directory

The `logs/` directory stores CSV files with recorded sensor data. A new log file is automatically created each time a browser connects to the `/stream` endpoint, and it is closed when the client disconnects.

**Log file naming:** `YYYYMMDD_HHMMSS.csv`  
Example: `20261229_131011.csv`

**Log file format:**
```
timestamp_ms,temperature_c,humidity_pct,lux
1000,23.5,65.3,520.0
2000,23.4,65.5,540.0
3000,23.6,65.1,530.0
```

**Key features:**
- One CSV file per client session
- Header row included automatically
- Data logged only while client is connected
- Files are created in `logs/` directory (created automatically if missing)
- Thread-safe logging ensures no interference with web streaming

---

**Author:** Arduino Sensor Visualizer Project  
**License:** MIT
