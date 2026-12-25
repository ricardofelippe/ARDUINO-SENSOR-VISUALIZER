# Arduino Sensor Visualizer — Arquitetura

## Objetivo
Ver no navegador, em tempo real, os dados de 3 sensores (temperatura, humidade, luz) de um Arduino ligado por USB serial. O desenvolvimento deve ser possível sem o Arduino ligado, alternando entre hardware real e simulado por uma única opção.

## Decisões
- Python (FastAPI + WebSockets), um gráfico por sensor.
- Windows (`COMx`, autodetecção via `serial.tools.list_ports`).
- **Formato CSV do Arduino:** `timestamp_ms,temperature_c,humidity_pct,lux`, uma linha por segundo (1 Hz), vírgula, ponto decimal.
- **Marca temporal absoluta:** vem do relógio do PC anfitrião. O `timestamp_ms` do Arduino (`millis()` desde o boot) é relativo e serve para o espaçamento exato entre amostras e para detectar reinício da placa.
- Chart.js via CDN. Sem persistência: só tempo real, buffer em memória.
- Hardware real e simulado alternáveis sem mudar código.

## Visão geral
```
                 ┌ RealSerial (pyserial, porta COMx) ┐
Arduino ─USB──>  │                                   ├─> SerialSource ──> parser ──> Clock ──> Hub ──WS /ws──> Navegador
                 └ SimulatedSerial (em memória)     ┘                    (ms -> hora do PC)    └ buffer (~600)
```
A simulação acontece na **camada da porta serial**, não depois do parser. `SimulatedSerial` expõe a mesma interface mínima do pyserial (`readline()`, `close()`, `is_open`) e produz linhas de bytes no formato do Arduino. Parser, relógio, tratamento de erros e Hub rodam com o mesmo código nos dois modos.

## Componentes
- **SerialSource** (thread, pois pyserial bloqueia): recebe uma fábrica de porta, lê linhas, faz parse, converte o tempo e entrega ao asyncio via `loop.call_soon_threadsafe`. Se a porta cair, tenta reabrir a cada 2 s e publica o estado.
- **Fábrica de porta:** `real_port(port, baud)` usa `serial.Serial`; `simulated_port(profile)` devolve `SimulatedSerial`. A escolha é feita num só lugar, em `main.py`.
- **Parser** (`server/parser.py`): função pura que valida e converte uma linha CSV.
- **Clock** (`server/clock.py`): converte `timestamp_ms` do Arduino em hora do PC. Relógio injetável para testes.
- **Hub** (asyncio): clientes WebSocket, buffer circular (`deque(maxlen=600)`, ~10 min a 1 Hz) e broadcast. Cliente lento é removido sem afetar os outros.
- **Frontend estático:** `index.html` + `app.js`, sem build.

## Marca temporal
- `millis()` zera a cada boot/reset e não tem data; a hora absoluta vem do PC.
- **Âncora:** na 1ª amostra, `anchor = pc_time_epoch − timestamp_ms/1000`. Depois, `t = anchor + timestamp_ms/1000`. Mantém o espaçamento exato do Arduino (sem jitter da serial/USB) e a hora absoluta do PC.
- **Reinício:** se `timestamp_ms` diminuir (placa resetou ou a porta reabriu), recalcula a âncora com a hora atual do PC.
- **Deriva:** `millis()` deriva ~0,1 a 0,5 %. Se `|t − pc_time|` passar de ~2 s, reancora e registra aviso no log.
- Cada amostra expõe `t` (epoch com fração) e `device_ms` (original).
- Navegador: `Intl.DateTimeFormat` (HH:mm:ss). A hora exibida é sempre a do PC anfitrião, mesmo que o navegador esteja em outra máquina.
- Eixo X temporal (Chart.js + `chartjs-adapter-date-fns` via CDN), janela deslizante de ~5 min, tooltip com a hora exata.
- Cabeçalho: relógio do anfitrião (`server_time` do `status`) e "última leitura há X s", destacado após ~3 s sem dados.
- No modo simulado o caminho é o mesmo: o simulador emite `timestamp_ms` próprio e o `Clock` converte igual.

## Alternar entre real e simulado
- CLI: `--source serial` (padrão) ou `--source sim`. Atalho: `--sim`.
- Ambiente: `SENSOR_SOURCE=sim`.
- `--source auto`: usa o Arduino se achar a porta; senão cai no simulado com aviso no log.
- O servidor envia `{"type":"status","source":"sim|serial",...}` e o navegador mostra um selo **SIMULADO** bem visível.

## Simulador (`SimulatedSerial`)
- Gera `timestamp_ms,temperature_c,humidity_pct,lux\n` a cada `--interval` (padrão 1000 ms), com `timestamp_ms` crescente desde zero ao abrir a "porta".
- Sinais: senoide + ruído. Temperatura 20–30 °C, humidade 40–70 % (inversamente correlacionada à temperatura), luz 0–1000 lux (ciclo mais lento).
- Reproduzível com `--seed 42`. `--speed N` acelera (ex.: 10x), com `timestamp_ms` acompanhando.
- Falhas opcionais (`--sim-faults`): linha truncada ao abrir (auto-reset), linha vazia/texto/coluna extra, reset do `timestamp_ms` para 0 no meio da execução, desconexão simulada (`SerialException` por alguns segundos).
- Cabeçalho opcional com `--sim-header`.
- Perfis opcionais em `sim_profiles/*.json` (faixa, período, ruído).

## Protocolo
**Arduino → PC:** CSV, uma linha por amostra, 9600 baud (configurável), terminador `\n` ou `\r\n`.
```
timestamp_ms,temperature_c,humidity_pct,lux
12000,23.4,51.0,310
```
- Parser: `strip().split(",")`; exatamente 4 colunas; coluna 0 inteiro não negativo; colunas 1 a 3 `float` finitos (rejeita `nan`/`inf`). Falha: descarta e conta.
- Cabeçalho opcional: se a primeira linha for texto não numérico, é ignorada.
- Validação de faixa (aviso, não descarta): humidade fora de 0–100, lux negativo.

**Servidor → navegador (JSON):**
```json
{"type":"config","sensors":[{"id":"temperature_c","label":"Temperatura","unit":"°C"},{"id":"humidity_pct","label":"Humidade","unit":"%"},{"id":"lux","label":"Luz","unit":"lux"}],"interval_ms":1000,"history":[]}
{"type":"sample","t":1735000000.000,"device_ms":12000,"values":[23.4,51.0,310]}
{"type":"status","source":"sim","serial":"connected","port":"COM3","server_time":1735000001.0,"dropped_lines":0}
```

## Estrutura de arquivos
```
requirements.txt          fastapi, uvicorn[standard], pyserial
server/
  main.py                 app FastAPI, /ws, serve static/, CLI
  ports.py                real_port, simulated_port, autodetecção (VID Arduino/CH340/FTDI), modo auto
  simulator.py            SimulatedSerial, geradores de sinal
  source.py               SerialSource (thread, parse, reconexão)
  parser.py               parse CSV (função pura)
  clock.py                timestamp_ms -> hora do PC, reset e deriva
  hub.py                  clientes, buffer, broadcast
static/
  index.html, app.js, style.css   3 cards com gráfico temporal, valor atual, mín/máx,
                                  selo SIMULADO, relógio do anfitrião, "última leitura",
                                  estado da conexão, reconexão do WS, pausa
arduino/sensor/sensor.ino  sketch de exemplo (millis() + 3 valores, delay de 1 s)
sim_profiles/*.json        perfis opcionais do simulador
tests/                     test_parser.py, test_clock.py, test_simulator.py
README.md                  instalação, alternar o modo, formato CSV
```
CLI de `main.py`: `--source`, `--sim`, `--port`, `--baud`, `--interval`, `--seed`, `--speed`, `--sim-faults`, `--sim-header`, `--host`.

## Pontos de atenção
- Porta serial exclusiva: fechar o Serial Monitor da IDE.
- Auto-reset ao abrir a porta: descartar linhas incompletas iniciais; `timestamp_ms` voltando a zero dispara reancoragem.
- Hora do PC sem NTP pode estar deslocada; o app apenas reflete o relógio do PC.
- Servir só em `127.0.0.1` por padrão.
- O simulador só garante o formato; o teste final com hardware real continua necessário.

## Verificação
1. `pip install -r requirements.txt`; `python -m server.main --sim`; abrir `http://localhost:8000`: 3 gráficos ao vivo a 1 Hz, selo SIMULADO, hora do PC no eixo X.
2. `pytest`: parser (válidas, 3 e 5 colunas, texto, `nan`, vazias, truncadas); clock (âncora, reset, deriva, relógio injetado); simulador (4 colunas, seed reproduzível, falhas).
3. `--sim --sim-faults --speed 10`: descarta linhas ruins, reancora após reset e recupera da desconexão.
4. `--source serial` com o Arduino: comparar com o Serial Monitor e conferir que a hora exibida bate com a do Windows.
