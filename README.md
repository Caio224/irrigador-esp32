# Irrigador automático com ESP32

Sistema autônomo de irrigação para plantas ornamentais (samambaia, lírio-da-paz e dracaena). Um sensor de solo RS-485 (CWT-soil) mede a umidade e a temperatura, e o ESP32 liga ou desliga uma válvula solenoide de 12 V conforme o perfil de cada espécie. O estado aparece em um display OLED, e o acompanhamento e o comando manual são feitos pelo celular, com o Blynk. A alimentação vem de um painel solar e de uma bateria de lítio, e a irrigação automática continua sem internet.

Projeto da disciplina de Sistemas Microprocessados (Engenharia Elétrica, UNIR, Porto Velho).

| Placa montada | Caixa impressa em 3D |
|---|---|
| ![Placa montada](hardware/fotos/placa_montada.jpeg) | ![Caixa impressa](hardware/fotos/caixa_impressa_montada.jpeg) |

## O que o sistema faz

- Lê umidade e temperatura do solo por Modbus RTU sobre RS-485 (4800 bit/s, 8N1, endereço 0x01).
- Aciona a válvula por um transistor TIP41C e um relé, com histerese por planta (limite para ligar e para desligar).
- Proteções: 3 leituras seguidas abaixo do limite para ligar, intervalo mínimo de 30 min entre ciclos, máximo de 2 min por irrigação e fechamento da válvula após 5 falhas seguidas do sensor.
- Mostra planta, umidade, temperatura e estado no OLED SSD1306.
- Publica os dados e recebe comandos pelo Blynk, sem bloquear o laço principal.
- Envia leituras e eventos da válvula por HTTP a um servidor próprio, que mostra o gráfico e exporta CSV.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `firmware/firmware_irrigador/` | Firmware do ESP32 (Arduino IDE) |
| `firmware/teste_leitura_sensor/` | Teste da leitura do sensor (7 registradores) |
| `firmware/teste_modbusmaster_esp32/` | Diagnóstico: varre baud e endereço Modbus para achar a configuração do sensor |
| `servidor/` | Servidor Python (`servidor.py`) e página do gráfico (`index.html`) |
| `calibracao/` | Script de calibração, dados do ensaio e figura do ajuste |
| `dados/` | Registro completo do servidor durante o ensaio de 07/12/2026 |
| `hardware/` | Esquemático, projeto KiCad, diagramas, modelos 3D da caixa e fotos |
| `ferramentas/` | `Coletor_ESP32.html`: lê a porta serial do ESP32 no navegador e gera CSV |
| `docs/` | Lista de datasheets e referências (os PDFs não estão no repositório) |

## Hardware

- ESP32-DEVKIT-V1
- Sensor de solo CWT-soil (RS-485), alimentado com 12 V
- Módulo MAX485 (5 V), com divisor resistivo de 1 kΩ + 1,8 kΩ na saída RO para o RX do ESP32
- Válvula solenoide de 12 V, relé de 12 V e transistor TIP41C (resistor de base de 470 Ω, pull-down de 10 kΩ, diodos 1N5408)
- Display OLED SSD1306 128×64 (I2C)
- Painel solar (cerca de 21 V), conversor XL6019 (buck-boost, ajustado para 12 V), BMS 3S 20 A, bateria de lítio de 12 V (2200 mAh) e conversor LM2596 (buck, 5 V)

| Sinal | GPIO |
|---|---|
| RS-485 RX / TX (RO / DI) | 16 (RX2) / 17 (TX2) |
| RS-485 DE e /RE (unidos) | 4 |
| Relé (via TIP41C) | 19 |
| OLED SDA / SCL | 21 / 22 |

A lógica do relé é invertida: nível baixo abre a válvula e nível alto fecha. O `setup()` coloca o pino em nível alto antes de configurá-lo como saída, para a válvula começar fechada. Com essa lógica, a válvula pode ficar aberta se o ESP32 perder a alimentação.

O projeto do KiCad está em `hardware/kicad/` e os modelos 3D da caixa (STL) em `hardware/mecanica/`.

## Firmware

Bibliotecas (Gerenciador de Bibliotecas da Arduino IDE): Blynk, ModbusMaster, Adafruit GFX e Adafruit SSD1306. O Wi-Fi e o HTTP vêm do núcleo do ESP32.

Antes de gravar, edite no início do arquivo:

- `BLYNK_TEMPLATE_ID` e `BLYNK_AUTH_TOKEN`
- `ssid` e `pass` (Wi-Fi de 2,4 GHz)
- `SERVIDOR_URL` e `SERVIDOR_TOKEN`
- `PERFIL_ATIVO` (0 samambaia, 1 lírio-da-paz, 2 dracaena)

**Não envie o token do Blynk nem a senha do Wi-Fi para o GitHub.** Os arquivos deste repositório trazem apenas marcadores.

Pinos virtuais do Blynk: V0 umidade, V1 temperatura, V2 irrigando, V3 irrigação manual, V4 modo automático e V5 status.

| Planta | Liga abaixo de | Desliga acima de |
|---|---|---|
| Samambaia | 40 % | 60 % |
| Lírio-da-paz | 35 % | 55 % |
| Dracaena | 25 % | 45 % |

Esses limites são iniciais e precisam ser validados (veja a seção de calibração).

## Servidor de dados

Recebe os dados do ESP32, grava em `dados.csv` e serve a página com o gráfico de umidade e temperatura, os eventos da válvula e o download do CSV. Usa só a biblioteca padrão do Python 3.

```
cd servidor
python3 servidor.py 8000 SEU-TOKEN      # no Windows: py servidor.py 8000 SEU-TOKEN
```

Troque `SEU-TOKEN` por um token só seu, com pelo menos 8 caracteres: o servidor não inicia sem ele, nem com valores de exemplo. O programa mostra o endereço do computador. Coloque-o em `SERVIDOR_URL` (por exemplo `http://192.168.0.23:8000/api/dados`) e use o mesmo token em `SERVIDOR_TOKEN` no firmware. Abra o site em `http://IP-DO-COMPUTADOR:8000`, e não o arquivo `index.html` direto. O ESP32 e o computador precisam estar na mesma rede.

![Página do servidor](hardware/fotos/grafico_temperatura_umidade.png)

Limitações: o computador precisa ficar ligado, o IP pode mudar sem reserva no roteador, e a comunicação é HTTP sem criptografia, adequada a rede local.

## Calibração do sensor

O sensor sai de fábrica calibrado para um solo padrão. Em solo argiloso, seco em estufa, ele indicou 19,6 %. A calibração foi feita por umedecimento incremental de uma amostra (700 cm³, 686 g de solo seco, etapas de 35 mL), e o ajuste linear resultou em:

```
umidade = 3,836 · leitura − 76,05     (R² = 0,953; RMSE = 1,60 %)
```

![Ajuste da calibração](calibracao/calibracao_ajuste.png)

Essa equação vale apenas para a faixa ensaiada, de 0 a cerca de 20 % de umidade, e a leitura quase não variou nas etapas mais úmidas. No firmware, ela está em `CAL_A` e `CAL_B`, e a chave `USAR_CALIBRACAO` liga ou desliga o seu uso. Para refazer o ajuste: `python3 calibracao/calibracao.py` (requer numpy, scipy e matplotlib).

## Dados do ensaio

`dados/servidor_dados_2026-12-07.csv` traz o registro completo do servidor (colunas: `data_hora`, `tipo`, `umidade_pct`, `temperatura_c`, `estado`, `modo`, `detalhe`). O firmware lê o sensor a cada 30 s e envia ao servidor a cada 10 s, então cada leitura aparece cerca de três vezes. O arquivo começa com uma leitura de teste (42,5 %), enviada à mão para verificar o servidor, que não faz parte da calibração.

O registro tem 7 ciclos de irrigação. Seis foram encerrados pela proteção de tempo máximo, com exatamente 120 s, e um foi parado manualmente após 8 s. Em cinco ciclos o intervalo desde o fechamento anterior foi de 30,5 min, e um ciclo, às 00:11, ocorreu 10,9 min depois do anterior (verificar se foi acionamento manual). Nos ciclos de 23:25 em diante, com o solo mais úmido do ensaio, a válvula abriu com a leitura em torno de 25 %, porque a umidade calibrada (cerca de 19 a 21 %) fica abaixo do limite para ligar de qualquer um dos três perfis.

## Estado do projeto

- Testado: leitura do sensor, acionamento da válvula conforme os limites, proteções do código (tempo máximo e intervalo mínimo), Blynk e envio ao servidor.
- Pendente: calibração em faixas mais úmidas, revalidação dos perfis, operação contínua com painel solar e bateria, e fechamento da válvula na falta de energia (usar o contato normalmente aberto do relé).

## Licença

Distribuído sob a licença MIT (veja o arquivo `LICENSE`). O sistema controla uma válvula de água e é um projeto acadêmico: teste-o com cuidado antes de qualquer uso sem supervisão.
