# SPEC — Arduino Sensor Visualizer

Especificação para o agente de programação. Leia `ARQUITETURA.md` antes de começar: ele é a fonte de verdade para componentes, protocolo JSON e marca temporal. Em caso de conflito, siga o `ARQUITETURA.md` e avise no relatório final.

---

## 1. Tarefa

Construir o **Arduino Sensor Visualizer**: um servidor Python (FastAPI + WebSocket) que lê linhas CSV de um Arduino pela porta serial USB (ou de um simulador) e mostra, num navegador, **3 gráficos em tempo real**: temperatura (°C), humidade (%) e luz (lux).

O app deve funcionar sem o Arduino ligado, alternando entre hardware real e simulado com uma única opção (`--source serial|sim|auto`, atalho `--sim`, ou variável `SENSOR_SOURCE`).

Ordem de entrega sugerida (cada passo com testes quando aplicável):
1. `server/parser.py` e `server/clock.py` (funções puras, com testes).
2. `server/simulator.py` (`SimulatedSerial`) e `server/ports.py` (`real_port`, `simulated_port`, autodetecção, modo `auto`).
3. `server/source.py` (`SerialSource`: thread, parse, reconexão) e `server/hub.py` (clientes, buffer, broadcast).
4. `server/main.py` (FastAPI, `/ws`, arquivos estáticos, CLI).
5. `static/index.html`, `static/app.js`, `static/style.css`.
6. `arduino/sensor/sensor.ino` e `README.md`.

## 2. Contexto

- **Usuário:** quer visualizar no navegador os dados de um sensor Arduino e desenvolver sem depender do hardware ligado.
- **Ambiente:** Windows; o Arduino aparece como porta `COMx`. O repositório está vazio, exceto `ARQUITETURA.md` e este arquivo.
- **Dados do Arduino:** CSV, uma linha por segundo (1 Hz), vírgula como separador, ponto decimal, 9600 baud:
  ```
  timestamp_ms,temperature_c,humidity_pct,lux
  12000,23.4,51.0,310
  ```
  `timestamp_ms` é o `millis()` do Arduino (relativo ao boot, sem data).
- **Hora absoluta:** vem do relógio do PC anfitrião. O `timestamp_ms` serve para o espaçamento entre amostras e para detectar reinício da placa. A lógica de âncora, reset e deriva está em `ARQUITETURA.md`, seção "Marca temporal".
- **Simulação:** acontece na camada da porta serial. `SimulatedSerial` imita a interface mínima do pyserial (`readline()`, `close()`, `is_open`) e emite linhas de bytes no mesmo formato, para que parser, clock, hub e frontend rodem o mesmo código nos dois modos.
- **Protocolo para o navegador:** mensagens JSON `config`, `sample` e `status`, com os campos descritos em `ARQUITETURA.md`, seção "Protocolo".

## 3. Restrições

**Tecnologia**
- Python 3 com FastAPI, uvicorn e pyserial. Única dependência extra permitida: pytest (testes). Registre tudo em `requirements.txt`.
- Frontend sem etapa de build: HTML, JS e CSS puros; Chart.js e `chartjs-adapter-date-fns` via CDN.

**Comportamento**
- Sem persistência: só tempo real, buffer circular em memória (`deque(maxlen=600)`).
- Servir apenas em `127.0.0.1` por padrão (`--host` para mudar).
- Porta serial padrão em autodetecção (VID Arduino/CH340/FTDI) quando `--port` não for dado.
- O parser exige exatamente 4 colunas, coluna 0 inteiro não negativo, colunas 1 a 3 `float` finitos (rejeita `nan`/`inf`). Linha inválida: descartar, contar em `dropped_lines`, nunca derrubar o servidor. Uma primeira linha de cabeçalho em texto é ignorada.
- Faixa fora do esperado (humidade fora de 0–100, lux negativo): só aviso no log, não descarta.
- Perda da porta: reabrir a cada 2 s e publicar o estado `disconnected`/`connected`.
- Hora exibida sempre vinda do PC anfitrião (`t`, `server_time`), nunca do relógio do navegador.
- No modo simulado, o navegador mostra um selo **SIMULADO** bem visível.
- Cliente WebSocket lento ou desconectado não pode afetar os outros nem o leitor serial.

**Qualidade**
- `parser` é função pura; `clock` aceita relógio injetável; escolha entre porta real e simulada num único ponto (`main.py`).
- Os testes não podem exigir hardware real nem acesso à internet.
- Não crie recursos fora do escopo (autenticação, banco de dados, exportação, configuração por arquivo).

**Processo**
- Não faça commit nem push. Não altere `ARQUITETURA.md` sem avisar; se achar que ele está errado, diga no relatório.
- Em dúvida entre duas interpretações, escolha a mais simples e registre a decisão no relatório.

## 4. Formato de saída

**Arquivos esperados**
```
requirements.txt
README.md
server/    main.py  ports.py  simulator.py  source.py  parser.py  clock.py  hub.py  __init__.py
static/    index.html  app.js  style.css
arduino/sensor/sensor.ino
tests/     test_parser.py  test_clock.py  test_simulator.py
```
`sim_profiles/*.json` é opcional.

**Comandos que devem funcionar**
```
pip install -r requirements.txt
python -m server.main --sim                      # http://localhost:8000, 3 gráficos, selo SIMULADO
python -m server.main --sim --sim-faults --speed 10
python -m server.main --source serial --port COM3
python -m server.main --source auto
pytest
```
Opções de CLI: `--source`, `--sim`, `--port`, `--baud`, `--interval`, `--seed`, `--speed`, `--sim-faults`, `--sim-header`, `--host`.

**Critérios de aceitação** (verifique cada um e relate o resultado)
1. `--sim` mostra 3 gráficos atualizando a 1 Hz, selo SIMULADO e hora do PC no eixo X.
2. `pytest` passa. Cobertura mínima: parser (linha válida, 3 e 5 colunas, texto, `nan`, vazia, truncada, cabeçalho); clock (âncora, reset de `timestamp_ms`, deriva, relógio injetado); simulador (4 colunas, mesma seed gera a mesma saída, falhas).
3. Com `--sim-faults --speed 10`: linhas inválidas são descartadas, o clock reancora após reset de `timestamp_ms` e a desconexão simulada é recuperada sem reiniciar o servidor.
4. Abrir a página depois de o servidor já estar rodando mostra o histórico recente (buffer).
5. Fechar e reabrir a aba reconecta o WebSocket automaticamente.
6. `sensor.ino` imprime `millis()` e os 3 valores no formato CSV acima, 1 linha por segundo.

**Relatório final** (texto curto, no fim da resposta)
- Lista dos arquivos criados.
- Como rodar em modo simulado e em modo real.
- Resultado de cada critério de aceitação e saída do `pytest`.
- O que **não** foi verificado (em especial, o teste com o Arduino real) e como o usuário deve testá-lo.
- Decisões tomadas onde a especificação era ambígua e quaisquer divergências do `ARQUITETURA.md`.
