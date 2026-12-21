# Spec: Arduino Mega sensor dashboard (v1)

## 1. Task

Build a system that shows temperature, humidity and motion from an Arduino Mega 2560 in a browser, over USB.

Deliver:

- Firmware (`src/main.cpp`, `platformio.ini`)
- Static web page (`web/index.html`, `web/style.css`, `web/app.js`)

**Start with Step 1 only** (see Constraints, "Steps").

## 2. Context

- The goal is learning, with a possible later move to real monitoring. Favor simple, readable code.
- The repository is new. It may contain `ARQUITETURA.md` and `PLANO.md`. If they conflict with this spec, stop and ask.
- Environment: Windows, Chrome, VS Code with PlatformIO.

Data flow: DHT11 and PIR -> Arduino Mega -> USB serial -> Web Serial API -> page.

| Sensor | Sensor pin | Mega pin |
|---|---|---|
| DHT11 module | VCC / DATA / GND | 5V / 2 / GND |
| PIR HC-SR501 | VCC / OUT / GND | 5V / 3 / GND |

Assumptions to confirm with the user before Step 1: Mega 2560, 3-pin DHT11 module, HC-SR501 PIR.

References:

- https://docs.platformio.org/en/latest/boards/atmelavr/megaatmega2560.html
- https://developer.mozilla.org/en-US/docs/Web/API/Web_Serial_API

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
- Web: plain HTML, CSS and JavaScript. No frameworks, build step, server or database.
- In `app.js`, keep transport, parsing and display separate.
- The page timestamps each message on arrival. The Arduino sends no date or time.
- Page text in Portuguese (Brazil).

### Behavior

- Read the DHT11 every 2 seconds using `millis()`. Check the PIR continuously.
- Send a message every 2 seconds and on every motion change.
- On DHT11 failure, send `null` for temperature and humidity and keep reporting motion.
- Open the port only after the user clicks "Conectar".
- Buffer incoming text until a newline. Ignore invalid lines.

| Situation | Page shows |
|---|---|
| Web Serial unavailable | Unsupported browser warning |
| Port closed or cable removed | "Desconectado" |
| Port open, no valid data yet | "Aguardando dados" |
| Valid data arriving | "Conectado" and current values |
| `null` readings | "Falha no DHT11", motion still updating |
| No valid data for over 6 s | "Sem dados recentes" |
| Port fails to open | Hint to close the serial monitor |

### Out of scope

Alerts, history, charts, remote access, Wi-Fi and running without the page open.

### Steps

| Step | Deliverable | Done when |
|---|---|---|
| 1 | Project setup and sensor test (a simple `delay()` is fine) | Serial monitor shows plausible readings |
| 2 | Final sending logic with `millis()` and motion changes | Motion changes appear without noticeable delay |
| 3 | Page connects to the port | Received lines appear on screen |
| 4 | Three cards and last motion time | Cards match the lines logged in the browser console |
| 5 | Failure handling | Every row in the situation table is verified |

## 4. Output format

For each step, reply in Portuguese (Brazil) with:

1. **Plano:** what changes and why (then wait for approval)
2. **Arquivos:** complete new files, or the exact file and excerpt to change
3. **Como testar:** numbered actions and expected results
4. **Commit:** suggested message

Serial output, one JSON object per line at 9600 baud:

```json
{"temperatura":24.0,"umidade":60,"movimento":1}
```

`temperatura` (°C) and `umidade` (%) are numbers or `null`. `movimento` is `0` or `1`. No debug text on the serial port.
