/*
  Leitura do sensor CWT-soil (RS485 / Modbus-RTU) - ESP32

  Portado do sketch que funcionou no Arduino: mesma consulta de 7 registradores,
  mesmo quadro de 19 bytes, mesmo CRC. Muda so a porta serial: SoftwareSerial
  foi trocado pela UART 2 (Serial2) do ESP32.

  Ligacoes:
    RO do modulo (via divisor 1k / 1,8k) -> GPIO 16 (RX2)
    DI do modulo                         -> GPIO 17 (TX2)
    DE e RE juntos                       -> GPIO 4
*/

#include <Arduino.h>

const uint8_t RX_PIN    = 16;  // RO do MAX485 (via divisor) -> RX2 do ESP32
const uint8_t TX_PIN    = 17;  // DI do MAX485               -> TX2 do ESP32
const uint8_t DE_RE_PIN = 4;   // DE e RE ligados juntos neste pino

uint16_t crc16(const uint8_t *d, uint8_t len) {
  uint16_t crc = 0xFFFF;
  for (uint8_t i = 0; i < len; i++) {
    crc ^= d[i];
    for (uint8_t b = 0; b < 8; b++)
      crc = (crc & 1) ? (crc >> 1) ^ 0xA001 : crc >> 1;
  }
  return crc;
}

void printHex(const uint8_t *d, uint8_t n) {
  for (uint8_t i = 0; i < n; i++) {
    if (d[i] < 16) Serial.print('0');
    Serial.print(d[i], HEX);
    Serial.print(' ');
  }
  Serial.println();
}

bool lerSensor(uint8_t *resp) {
  uint8_t req[8] = {0x01, 0x03, 0x00, 0x00, 0x00, 0x07, 0, 0};
  uint16_t c = crc16(req, 6);
  req[6] = c & 0xFF;   // CRC low primeiro
  req[7] = c >> 8;

  while (Serial2.available()) Serial2.read();   // limpa lixo antigo

  digitalWrite(DE_RE_PIN, HIGH);            // modo transmissao
  delay(2);
  Serial2.write(req, 8);
  Serial2.flush();                          // no ESP32 o write e assincrono: espera o ultimo byte sair
  delay(2);
  digitalWrite(DE_RE_PIN, LOW);             // modo recepcao
  while (Serial2.available()) Serial2.read();  // descarta lixo gerado na troca de direcao

  uint8_t buf[40];
  uint8_t n = 0;
  unsigned long t0 = millis();
  while (millis() - t0 < 1000 && n < sizeof(buf)) {
    if (Serial2.available()) buf[n++] = Serial2.read();
  }

  // Procura o quadro: 01 03 0E + 14 bytes de dados + 2 de CRC = 19 bytes
  for (uint8_t i = 0; i + 19 <= n; i++) {
    if (buf[i] == 0x01 && buf[i + 1] == 0x03 && buf[i + 2] == 0x0E) {
      uint16_t calc = crc16(&buf[i], 17);
      uint16_t recv = buf[i + 17] | (buf[i + 18] << 8);
      if (calc == recv) {
        memcpy(resp, &buf[i], 19);
        return true;
      }
      Serial.println(F("Quadro encontrado, mas CRC invalido"));
    }
  }

  Serial.print(F("Recebido ("));
  Serial.print(n);
  Serial.print(F(" bytes): "));
  printHex(buf, n);
  return false;
}

void setup() {
  Serial.begin(115200);
  Serial2.begin(4800, SERIAL_8N1, RX_PIN, TX_PIN);
  pinMode(DE_RE_PIN, OUTPUT);
  digitalWrite(DE_RE_PIN, LOW);   // comeca em recepcao
  delay(2000);                    // estabilizacao do sensor
  Serial.println(F("\nLeitura do sensor iniciada"));
}

void loop() {
  uint8_t r[19];

  if (lerSensor(r)) {
    uint16_t umid = (r[3] << 8) | r[4];
    int16_t  temp = (int16_t)((r[5] << 8) | r[6]);   // com sinal
    uint16_t ec   = (r[7] << 8) | r[8];
    uint16_t ph   = (r[9] << 8) | r[10];
    uint16_t nit  = (r[11] << 8) | r[12];
    uint16_t fos  = (r[13] << 8) | r[14];
    uint16_t pot  = (r[15] << 8) | r[16];

    Serial.print(F("Umidade: "));     Serial.print(umid / 10.0, 1); Serial.println(F(" %"));
    Serial.print(F("Temperatura: ")); Serial.print(temp / 10.0, 1); Serial.println(F(" C"));
    Serial.print(F("EC: "));          Serial.print(ec);            Serial.println(F(" uS/cm"));
    Serial.print(F("pH: "));          Serial.println(ph / 10.0, 1);
    Serial.print(F("N: "));           Serial.print(nit);           Serial.println(F(" mg/kg"));
    Serial.print(F("P: "));           Serial.print(fos);           Serial.println(F(" mg/kg"));
    Serial.print(F("K: "));           Serial.print(pot);           Serial.println(F(" mg/kg"));
    Serial.println();
  } else {
    Serial.println(F("Sem resposta valida (verifique A/B, alimentacao, GND comum)\n"));
  }

  delay(2000);
}
