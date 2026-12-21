# Arquitetura: painel de sensores com Arduino Mega (versão 1)

Status: desenho definido, implementação não iniciada. As etapas de trabalho ficam em `PLANO.md`.

## 1. Objetivo e escopo

Mostrar no navegador a temperatura, a umidade e o movimento medidos por um Arduino Mega ligado por USB. O foco é aprendizado, com possibilidade de evoluir para monitoramento.

Dentro do escopo: leitura dos sensores, envio serial e painel no computador local.

Fora do escopo: alertas, histórico, gráficos, acesso remoto e funcionamento sem a página aberta.

## 2. Visão geral

```mermaid
flowchart LR
    DHT[DHT11] -->|pino 2| MEGA[Arduino Mega 2560]
    PIR[PIR HC-SR501] -->|pino 3| MEGA
    MEGA -->|USB serial, 9600 baud| APP[app.js no Chrome]
    APP --> TELA[Painel]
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
2. Ler o DHT11 a cada 2 segundos, controlando o tempo com `millis()`.
3. Verificar o PIR continuamente.
4. Enviar uma mensagem a cada 2 segundos e sempre que o estado do movimento mudar.

O firmware não guarda histórico nem decide como os dados aparecem.

Configuração do PlatformIO (`platformio.ini`):

| Parâmetro | Valor |
|---|---|
| platform | atmelavr |
| board | megaatmega2560 |
| framework | arduino |
| monitor_speed | 9600 |
| bibliotecas | DHT sensor library e Adafruit Unified Sensor |

## 5. Contrato de dados

Uma mensagem por linha, em JSON, terminada por quebra de linha.

```json
{"temperatura":24.0,"umidade":60,"movimento":1}
```

| Campo | Tipo | Unidade ou valores |
|---|---|---|
| `temperatura` | número ou `null` | graus Celsius |
| `umidade` | número ou `null` | umidade relativa em % |
| `movimento` | inteiro | 0 (sem sinal) ou 1 (detectado) |

Regras:

- Falha no DHT11: `temperatura` e `umidade` vão como `null`.
- A mensagem enviada por mudança de movimento repete a última leitura do DHT11.
- Nenhum texto de depuração é misturado às linhas JSON.
- O Arduino não envia data nem hora. Quem registra o horário é o navegador.

## 6. Aplicação web (`web/`)

| Arquivo | Responsabilidade |
|---|---|
| `index.html` | Estrutura: botão, estado da conexão e três cartões |
| `style.css` | Aparência |
| `app.js` | Conexão, leitura, interpretação e exibição |

Separação interna do `app.js`:

| Parte | O que faz |
|---|---|
| Transporte | Abre a porta e entrega linhas completas de texto |
| Interpretação | Converte a linha em objeto e valida os campos |
| Exibição | Atualiza os cartões e o estado |

Para trocar o USB por outro meio no futuro, a principal mudança será no transporte.

### Fluxo de funcionamento

```mermaid
sequenceDiagram
    participant U as Usuário
    participant P as Página
    participant A as Arduino Mega
    U->>P: clica em Conectar
    P->>U: pede a escolha da porta
    U->>P: seleciona o Mega
    P->>A: abre a porta a 9600 baud
    Note over A: o Mega normalmente reinicia
    loop enquanto conectado
        A->>P: linha JSON
        P->>U: atualiza o painel
    end
```

A página acumula os bytes recebidos até a quebra de linha, pois uma mensagem pode chegar em pedaços. Linhas inválidas, comuns logo após a conexão, são ignoradas.

## 7. Estados e falhas

| Situação | Como é percebida | O que a tela mostra |
|---|---|---|
| Navegador sem Web Serial | `navigator.serial` não existe | Aviso para usar um navegador compatível |
| Desconectado | Porta ainda não aberta ou fechada | "Desconectado" e botão "Conectar" |
| Aguardando dados | Porta aberta, sem mensagem válida | "Aguardando dados" |
| Conectado | Mensagens válidas chegando | Valores atualizados |
| Falha do DHT11 | Campos `null` | "Falha no DHT11", com movimento ativo |
| Dados parados | Mais de 6 segundos sem mensagem válida | "Sem dados recentes" |
| Porta ocupada | Erro ao abrir | Orientação para fechar o monitor serial |
| Cabo removido | Erro de leitura ou evento de desconexão | "Desconectado" |

O limite de 6 segundos equivale a três ciclos de envio e pode ser ajustado nos testes.

## 8. Execução

- Desenvolvimento: servir a pasta `web/` com a extensão Live Server do VS Code.
- Publicação opcional: GitHub Pages, que usa HTTPS. A forma de publicar a pasta `web/` será definida se isso for necessário.
- A porta serial atende um programa por vez: fechar o monitor serial antes de conectar a página.

## 9. Estrutura do repositório

```
/
├── ARQUITETURA.md
├── PLANO.md
├── platformio.ini
├── src/
│   └── main.cpp
└── web/
    ├── index.html
    ├── style.css
    └── app.js
```

## 10. Decisões

| Decisão | Motivo | Consequência |
|---|---|---|
| USB com Web Serial | O Mega não tem Wi-Fi e o uso é local | Funciona só no computador conectado |
| Sem servidor ou banco | Menos partes para aprender e manter | Sem histórico |
| JSON por linha | Fácil de ler e reaproveitar | Exige montar as linhas na página |
| Hora no navegador | O Mega não tem relógio de data e hora embutido | Horário é o da chegada da mensagem |
| DHT11 | Suficiente para aprender | Precisão limitada |

## 11. Referências

- Arduino Mega 2560: https://docs.arduino.cc/hardware/mega-2560/
- Web Serial API: https://developer.mozilla.org/en-US/docs/Web/API/Web_Serial_API
- PlatformIO, Mega 2560: https://docs.platformio.org/en/latest/boards/atmelavr/megaatmega2560.html
- Sensores DHT: https://learn.adafruit.com/dht
- Sensor PIR: https://learn.adafruit.com/pir-passive-infrared-proximity-motion-sensor
