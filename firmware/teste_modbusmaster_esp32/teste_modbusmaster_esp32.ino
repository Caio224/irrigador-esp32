/*
  Teste com biblioteca ModbusMaster (Doc Walker) - sensor CWT-soil no ESP32

  Ao iniciar, varre baud (4800, 9600, 2400) e endereco (01 e FF/broadcast),
  mostrando o codigo de erro de cada tentativa. Depois le os registradores
  em loop com a configuracao que funcionou (ou 4800 / 01 se nenhuma funcionou).

  Ligacoes:
    RO do modulo (via divisor) -> GPIO 16
    DI do modulo               -> GPIO 17
    DE e RE juntos             -> GPIO 4
*/

#include <Arduino.h>
#include <ModbusMaster.h>

constexpr uint8_t PIN_RX    = 16;
constexpr uint8_t PIN_TX    = 17;
constexpr uint8_t PIN_DE_RE = 4;

ModbusMaster node;

void preTransmission() {
  digitalWrite(PIN_DE_RE, HIGH);
}

void postTransmission() {
  digitalWrite(PIN_DE_RE, LOW);
  while (Serial2.available()) Serial2.read();  // descarta lixo gerado durante a transmissao
}

const char *nomeErro(uint8_t r) {
  switch (r) {
    case 0x00: return "sucesso";
    case 0x01: return "excecao: funcao ilegal";
    case 0x02: return "excecao: endereco de dados ilegal";
    case 0x03: return "excecao: valor de dados ilegal";
    case 0x04: return "excecao: falha do escravo";
    case 0xE0: return "resposta de OUTRO endereco (o sensor respondeu!)";
    case 0xE1: return "funcao invalida na resposta";
    case 0xE2: return "timeout: nenhuma resposta";
    case 0xE3: return "CRC invalido";
    default:   return "erro desconhecido";
  }
}

void configurar(uint32_t baud, uint8_t addr) {
  Serial2.end();
  Serial2.begin(baud, SERIAL_8N1, PIN_RX, PIN_TX);
  delay(50);
  node.begin(addr, Serial2);
  node.preTransmission(preTransmission);    // begin() zera os callbacks
  node.postTransmission(postTransmission);
}

void varredura(uint32_t &baudOk, uint8_t &addrOk, bool &achou) {
  const uint32_t bauds[] = {4800, 9600, 2400};
  const uint8_t  addrs[] = {0x01, 0xFF};
  achou = false;

  Serial.println("\n=== Varredura de baud e endereco (cada tentativa leva ate 2 s) ===");
  for (uint8_t b = 0; b < 3; b++) {
    for (uint8_t a = 0; a < 2; a++) {
      configurar(bauds[b], addrs[a]);
      uint8_t r = node.readHoldingRegisters(0x0000, 1);
      Serial.printf("baud %lu | addr 0x%02X -> 0x%02X (%s)\n",
                    (unsigned long)bauds[b], addrs[a], r, nomeErro(r));
      if (r == node.ku8MBSuccess && !achou) {
        achou = true;
        baudOk = bauds[b];
        addrOk = addrs[a];
      }
    }
  }
  Serial.println("=== Fim da varredura ===");
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_DE_RE, OUTPUT);
  digitalWrite(PIN_DE_RE, LOW);
  delay(2000);  // estabilizacao do sensor

  uint32_t baudOk = 4800;
  uint8_t addrOk = 0x01;
  bool achou = false;
  varredura(baudOk, addrOk, achou);

  if (achou) {
    Serial.printf("\nSensor encontrado: baud %lu, endereco 0x%02X\n", (unsigned long)baudOk, addrOk);
  } else {
    Serial.println("\nNenhuma combinacao funcionou. Seguindo com 4800 / 0x01.");
  }
  configurar(baudOk, addrOk);
}

void loop() {
  uint8_t usados = 7;
  uint8_t r = node.readHoldingRegisters(0x0000, 7);

  // Excecao Modbus = sensor respondeu mas nao aceita 7 registradores (modelo sem NPK)
  if (r >= 0x01 && r <= 0x04) {
    usados = 4;
    r = node.readHoldingRegisters(0x0000, 4);
  }

  if (r == node.ku8MBSuccess) {
    Serial.printf("\n--- leitura OK | %u registradores ---\n", usados);
    Serial.printf("Umidade:       %.1f %%\n", node.getResponseBuffer(0) / 10.0);
    Serial.printf("Temperatura:   %.1f C\n", (int16_t)node.getResponseBuffer(1) / 10.0);  // com sinal
    Serial.printf("Condutividade: %u uS/cm\n", node.getResponseBuffer(2));
    Serial.printf("pH:            %.1f\n", node.getResponseBuffer(3) / 10.0);
    if (usados == 7) {
      Serial.printf("Nitrogenio:    %u mg/kg\n", node.getResponseBuffer(4));
      Serial.printf("Fosforo:       %u mg/kg\n", node.getResponseBuffer(5));
      Serial.printf("Potassio:      %u mg/kg\n", node.getResponseBuffer(6));
    }
  } else {
    Serial.printf("\nFALHA: 0x%02X (%s)\n", r, nomeErro(r));
  }

  delay(2000);
}
