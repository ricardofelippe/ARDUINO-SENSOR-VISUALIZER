# Spec: Arduino Mega sensor dashboard (v2)

## 1. Task

Build a system that shows temperature, humidity and motion from an Arduino Mega 2560 in a browser, in real time, over USB. A local Python server reads the data and sends it to the page. A simulated data source lets the page be tested without the Arduino.

Deliver:

- Firmware (`src/main.cpp`, `platformio.ini`)
- Server (`server/main.py`, `server/sources.py`, `server/requirements.txt`)
- Static web page (`web/index.html`, `web/style.css`, `web/app.js`)

**Start with Step 1 only** (see Constraints, "Steps").

## 2. Context

- The goal is learning, with a possible later move to real monitoring. Favor simple, readable code.
- The repository may contain `ARQUITETURA.md`. If it conflicts with this spec, stop and ask.
- Environment: Windows, Chrome, VS Code with PlatformIO, Python.

Data flow: DHT11 and PIR -> Arduino Mega -> USB serial -> Python server (`SerialSource`) -> WebSocket -> page.
Simulated flow: `SimulatedSource` -> Python server -> WebSocket -> page.

| Sensor | Sensor pin | Mega pin |
|---|---|---|
| DHT11 module | VCC / DATA / GND | 5V / 2 / GND |
| PIR HC-SR501 | VCC / OUT / GND | 5V / 3 / GND |

Assumptions to confirm with the user before Step 1: Mega 2560, 3-pin DHT11 module, HC-SR501 PIR.

References:

- https://docs.platformio.org/en/latest/boards/atmelavr/megaatmega2560.html
- https://fastapi.tiangolo.com/advanced/websockets/
- https://pyserial.readthedocs.io/
- https://www.chartjs.org/docs/latest/

## 3. Constraints

### Working method

- Before each step, explain what you will change and why, then wait for approval.
- One change at a time. After each step, wait for the user to test on real hardware and confirm.
- Never report a hardware behavior as tested if you have not observed it.
- Preserve what already works. Do not add features outside this spec without discussing them.
- At the end of each step, suggest a commit message.

### Technical

- PlatformIO: `platform = atmelavr`, `board = megaatmega2560`, `framework = arduino`, `monitor_speed = 9600`.
- Libraries: Adafruit DHT sensor library and Adafruit Unified Sensor.
- Server: Python with FastAPI and uvicorn (WebSocket), and pyserial. No database.
- Data source: an abstract `DataSource` with `read() -> dict`, implemented by `SerialSource` and `SimulatedSource`. The source is chosen at startup.
- The server reads the source in a background thread and hands each reading to the asyncio loop with `run_coroutine_threadsafe`, then broadcasts it over WebSocket.
- Web: plain HTML, CSS and JavaScript with Chart.js (loaded from a CDN). No frameworks and no build step.
- In `app.js`, keep transport, parsing and display separate.
- The server timestamps each reading on arrival (`hora`, Unix ms). The Arduino sends no date or time.
- Page text in Portuguese (Brazil).

### Behavior

- Read the DHT11 and the PIR every 1 second using `millis()` on the Arduino.
- Send one CSV line every 1 second, with fields in the order `temperatura,umidade,movimento`.
- On DHT11 failure, send `null` for temperature and humidity and keep reporting motion.
- The serial port is opened by the server only when it starts with `--source serial`.
- The serial reader buffers incoming text until a newline. Invalid lines are ignored.
- The simulated source produces readings at the same 1 Hz rate and in the same format.
- The page connects to the server's WebSocket and reconnects if the connection drops.

| Situation | Page shows |
|---|---|
| WebSocket closed | "Servidor desconectado", with reconnection |
| WebSocket open, no reading yet | "Aguardando dados" |
| Valid readings arriving | "Conectado" and current values, with charts |
| `null` readings | "Falha no DHT11", motion still updating |
| No valid reading for over 6 s | "Sem dados recentes" |
| Serial port fails to open (server) | Message in the server terminal and "Porta indisponível" on the page |

### Out of scope

Alerts, stored history, remote access, Wi-Fi and running without the server.

Charts show only the live window, not history.

### Steps

| Step | Deliverable | Done when |
|---|---|---|
| 1 | Firmware sends CSV every 1 s (sensor test with `delay()` is fine) | Serial monitor shows plausible CSV lines |
| 2 | Firmware uses `millis()` and reads DHT11 and PIR as specified | Lines keep a 1 s rhythm and motion changes show within 1 s |
| 3 | Server with `SerialSource` broadcasts readings over WebSocket | A WebSocket client receives the lines from the Mega |
| 4 | Server with `SimulatedSource` and `--source` option | A WebSocket client receives simulated readings in the same format |
| 5 | Page connects to the server and shows three cards | Cards match the readings logged in the browser console |
| 6 | Charts and failure handling | Every row in the situation table is verified |

## 4. Output format

For each step, reply in Portuguese (Brazil) with:

1. **Plano:** what changes and why (then wait for approval)
2. **Arquivos:** complete new files, or the exact file and excerpt to change
3. **Como testar:** numbered actions and expected results
4. **Commit:** suggested message

Serial output, one CSV line per reading at 9600 baud:

```text
24.0,60,1
```

`temperatura` (°C) and `umidade` (%) are numbers or `null`. `movimento` is `0` or `1`. No debug text on the serial port.

WebSocket message from the server to the page:

```json
{"temperatura":24.0,"umidade":60,"movimento":1,"hora":1767225600000}
```
