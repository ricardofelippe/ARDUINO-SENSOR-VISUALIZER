"""Flask web server for real-time sensor data streaming and visualization.

This module implements the HTTP API for the sensor visualizer: a root route
serving an HTML dashboard and an SSE /stream endpoint that sends live sensor
readings. The key design decision is to use Server-Sent Events (SSE) instead of
WebSockets—SSE is simpler to implement, works over standard HTTP, and pairs well
with the streaming model here: each reading is parsed from raw serial data, logged
to CSV (via the Logger), and immediately yielded to all connected browsers as JSON.
The stream automatically handles client connect/disconnect lifecycle, ensuring
the logger only writes when clients are actively listening."""

import json
from flask import Flask, Response, render_template, stream_with_context
from config import USE_MOCK
from logger import Logger

if USE_MOCK:
    from mock_serial import MockSerial
else:
    from serial_reader import SerialReader

app = Flask(__name__)
logger = Logger()


def _create_serial():
    return MockSerial() if USE_MOCK else SerialReader()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/stream")
def stream():
    def generate():
        serial = _create_serial()
        logger.client_connected()
        try:
            while True:
                line = serial.readline()
                if not line:
                    continue

                text = line.decode("utf-8", errors="replace").strip()
                if not text:
                    continue

                parts = [p.strip() for p in text.split(",")]
                if len(parts) < 4:
                    continue

                try:
                    payload = {
                        "timestamp_ms": int(parts[0]),
                        "temperature_c": float(parts[1]),
                        "humidity_pct": float(parts[2]),
                        "lux": float(parts[3]),
                    }
                except ValueError:
                    continue

                logger.log(payload)
                yield f"data: {json.dumps(payload)}\n\n"
        except GeneratorExit:
            pass
        finally:
            serial.close()
            logger.client_disconnected()

    headers = {
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    }
    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers=headers,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True, threaded=True)