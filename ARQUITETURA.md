# Arquitetura: painel de sensores com Arduino Mega (versão 2)

Status: desenho definido, implementação não iniciada. Os requisitos e as etapas de trabalho ficam em `SPEC.md`.

## 1. Objetivo e escopo

Mostrar no navegador, em tempo real, a temperatura, a umidade e o movimento medidos por um Arduino Mega ligado por USB. O foco é aprendizado, com possibilidade de evoluir para monitoramento.

Dentro do escopo: leitura dos sensores, envio serial, servidor local, painel com cartões e gráficos ao vivo, e uma fonte simulada de dados para testar sem o Arduino.

Fora do escopo: alertas, histórico em banco de dados, acesso remoto e funcionamento sem o servidor em execução.

## 2. Visão geral

```text
+--------------------+      CSV line / 1 Hz      +--------------------+
| Arduino (USB)      | ------------------------> | SerialSource       |
|         OR         |                           +--------------------+
| SimulatedSource    |      internal / 1 Hz      | .read() -> dict    |
+--------------------+ ------------------------> | DataSource ABC     |
                                                   +--------------------+
                                                             |
                                                             v
                                                   +--------------------+
                                                   | Background thread  |
                                                   | (serial reader     |
                                                   | loop)              |
                                                   +--------------------+
                                                             |
                                                   run_coroutine_threadsafe
                                                             |
                                                             v
                                                   +--------------------+
                                                   | FastAPI + asyncio  |
                                                   | event loop         |
                                                   +--------------------+
                                                             |
                                                   WebSocket broadcast
                                                             |
                                                             v
                                                   +--------------------+
                                                   | Browser            |
                                                   | (index.html)       |
                                                   | Chart.js, plain JS |
                                                   +--------------------+
```

## 3. Hardware

| Item | Função |
|---|---|
| Arduino Mega 2560 | Lê os sensores e envia os dados |
| Módulo DHT11 | Temperatura e umidade |
| PIR HC-SR501 | Detecção de movimento |
| Cabo USB | Alimentação e comunicação |

| Sensor | Pino do sensor | Pino no Mega |
|---|---|---|
| DHT11 | VCC | 5V |
| DHT11 | DATA | 2 |
| DHT11 | GND | GND |
| PIR | VCC | 5V |
| PIR | OUT | 3 |
| PIR | GND | GND |

Observações:

- Montar com o USB desconectado e conferir os nomes impressos nos módulos.
- O PIR precisa de cerca de um minuto para estabilizar após ser ligado.
- Os ajustes de sensibilidade e tempo do PIR alteram a duração do sinal de movimento.
- Um DHT11 solto (4 pinos) exige resistor de 10 kΩ entre DATA e VCC.

## 4. Firmware (`src/main.cpp`)

Responsabilidades:

1. Inicializar a porta serial, o DHT11 e o pino do PIR.
2. Ler o DHT11 e o PIR a cada 1 segundo, controlando o tempo com `millis()`.
3. Enviar uma linha CSV a cada 1 segundo.

O firmware não guarda histórico nem decide como os dados aparecem.

Configuração do PlatformIO (`platformio.ini`):

| Parâmetro | Valor |
|---|---|
| platform | atmelavr |
| board | megaatmega2560 |
| framework | arduino |
| monitor_speed | 9600 |
| bibliotecas | DHT sensor library e Adafruit Unified Sensor |

## 5. Contratos de dados

### 5.1 Arduino para servidor (serial)

Uma leitura por linha, em CSV, terminada em quebra de linha. Ordem fixa das colunas:

```text
24.0,60,1
```

| Coluna | Tipo | Unidade ou valores |
|---|---|---|
| `temperatura` | número ou `null` | graus Celsius, uma casa decimal |
| `umidade` | número ou `null` | umidade relativa em % |
| `movimento` | inteiro | 0 (sem sinal) ou 1 (detectado) |

Regras:

- Falha no DHT11: `temperatura` e `umidade` vão como `null`.
- Nenhum texto de depuração é misturado às linhas CSV.
- O Arduino não envia data nem hora.

### 5.2 Servidor para navegador (WebSocket)

Cada leitura válida é enviada a todas as páginas conectadas, em JSON:

```json
{"temperatura":24.0,"umidade":60,"movimento":1,"hora":1767225600000}
```

O campo `hora` é o instante em milissegundos (Unix) em que o servidor leu a linha. Ele é adicionado pelo servidor, não pelo Arduino.

## 6. Servidor (`server/`)

| Arquivo | Responsabilidade |
|---|---|
| `sources.py` | Classe abstrata `DataSource` com `read() -> dict`, e as implementações `SerialSource` e `SimulatedSource` |
| `main.py` | Aplicação FastAPI: thread de leitura, envio por WebSocket e arquivos estáticos de `web/` |
| `requirements.txt` | `fastapi`, `uvicorn` e `pyserial` |

Fontes de dados:

| Fonte | O que faz |
|---|---|
| `SerialSource` | Abre a porta USB a 9600 baud, lê linhas CSV e devolve um dicionário. Ignora linhas inválidas |
| `SimulatedSource` | Gera leituras internas a 1 Hz, no mesmo formato. Usada para testar sem o Arduino |

A fonte é escolhida ao iniciar o servidor, por opção de linha de comando (`--source serial` ou `--source simulated`).

Fluxo no servidor:

1. Uma thread em segundo plano chama `read()` da fonte em laço.
2. Cada leitura é entregue ao loop do asyncio com `run_coroutine_threadsafe`.
3. O loop acrescenta `hora` e envia a leitura por WebSocket a todos os clientes.

Essa separação permite trocar a fonte sem mexer no envio nem na página.

## 7. Aplicação web (`web/`)

| Arquivo | Responsabilidade |
|---|---|
| `index.html` | Estrutura: estado da conexão, três cartões e área dos gráficos |
| `style.css` | Aparência |
| `app.js` | Conexão WebSocket, interpretação das mensagens e exibição com Chart.js |

Separação interna do `app.js`:

| Parte | O que faz |
|---|---|
| Transporte | Abre o WebSocket com o servidor e reconecta se ele cair |
| Interpretação | Valida os campos da mensagem JSON |
| Exibição | Atualiza os cartões, o estado e os gráficos |

Chart.js é carregado por CDN, sem etapa de build.

### Fluxo de funcionamento

```mermaid
sequenceDiagram
    participant U as Usuário
    participant S as Servidor
    participant F as Fonte (serial ou simulada)
    participant P as Página
    U->>S: inicia o servidor com a fonte escolhida
    U->>P: abre http://localhost:8000
    P->>S: conecta o WebSocket
    loop a cada 1 s
        F->>S: leitura
        S->>P: mensagem JSON com hora
        P->>U: atualiza cartões e gráficos
    end
```

## 8. Estados e falhas

| Situação | Como é percebida | O que a tela mostra |
|---|---|---|
| Página sem WebSocket | Conexão com o servidor fechada | "Servidor desconectado", com tentativa de reconexão |
| Aguardando dados | WebSocket aberto, sem leitura ainda | "Aguardando dados" |
| Conectado | Leituras válidas chegando | Valores atualizados e gráficos |
| Falha do DHT11 | Campos `null` | "Falha no DHT11", com movimento ativo |
| Dados parados | Mais de 6 segundos sem leitura válida | "Sem dados recentes" |
| Porta ocupada | Erro ao abrir a porta no servidor | Mensagem no terminal do servidor e "Porta indisponível" na página |
| Cabo removido | Erro de leitura na `SerialSource` | Thread tenta reabrir a porta; página mostra "Sem dados recentes" |

O limite de 6 segundos equivale a seis ciclos de 1 segundo e pode ser ajustado nos testes.

## 9. Execução

- Instalar dependências: `pip install -r server/requirements.txt`.
- Com o Arduino: `python -m uvicorn server.main:app --source serial` (ou a opção de fonte definida em `main.py`), com o Mega ligado por USB.
- Sem o Arduino: mesmo comando com a fonte simulada.
- Abrir `http://localhost:8000` no navegador.
- A porta serial atende um programa por vez: fechar o monitor serial antes de iniciar o servidor com `SerialSource`.

## 10. Estrutura do repositório

```
/
├── ARQUITETURA.md
├── SPEC.md
├── platformio.ini
├── src/
│   └── main.cpp
├── server/
│   ├── main.py
│   ├── sources.py
│   └── requirements.txt
├── tools/
│   ├── mock_serial.py
│   └── requirements.txt
└── web/
    ├── index.html
    ├── style.css
    └── app.js
```

## 11. Decisões

| Decisão | Motivo | Consequência |
|---|---|---|
| Servidor FastAPI local | Permite usar uma fonte abstrata (serial ou simulada) e enviar a todas as páginas | Exige rodar o servidor, e a página não funciona só abrindo o arquivo |
| Leitura a cada 1 s, sem envio extra na mudança de movimento | Mesmo ritmo para serial e simulador, e um formato único | O movimento pode demorar até 1 s para aparecer |
| CSV no serial | Linha curta, fácil de ler e de fazer `split` | Sem nomes de campo; a ordem das colunas precisa ser respeitada |
| Hora no servidor | Um único relógio para todas as páginas | O Mega continua sem relógio |
| Gráficos ao vivo com Chart.js | Acompanhar a variação das leituras | Gráficos só mostram a janela atual, sem histórico |
| DHT11 | Suficiente para aprender | Precisão limitada |

## 12. Referências

- Arduino Mega 2560: https://docs.arduino.cc/hardware/mega-2560/
- PlatformIO, Mega 2560: https://docs.platformio.org/en/latest/boards/atmelavr/megaatmega2560.html
- FastAPI, WebSocket: https://fastapi.tiangolo.com/advanced/websockets/
- pyserial: https://pyserial.readthedocs.io/
- Chart.js: https://www.chartjs.org/docs/latest/
- Sensores DHT: https://learn.adafruit.com/dht
- Sensor PIR: https://learn.adafruit.com/pir-passive-infrared-proximity-motion-sensor
