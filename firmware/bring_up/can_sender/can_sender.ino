#include <SPI.h>
#include <mcp_can.h>

MCP_CAN CAN(10);                  // CS sur D10
const bool LOOPBACK_TEST = false; // false = test réel sur le bus

void setup() {
  Serial.begin(115200);
  Serial.println("CAN SENDER STARTING");
  while (CAN.begin(MCP_ANY, CAN_500KBPS, MCP_8MHZ) != CAN_OK) {
    Serial.println("Init failed, retrying");
    delay(500);
  }
  CAN.setMode(LOOPBACK_TEST ? MCP_LOOPBACK : MCP_NORMAL);
  Serial.println(LOOPBACK_TEST ? "SENDER READY (LOOPBACK)" : "SENDER READY (NORMAL)");
}

void loop() {
  byte data[5] = {'H', 'E', 'L', 'L', 'O'};
  byte rc = CAN.sendMsgBuf(0x100, 0, 5, data);

  Serial.print("rc=");       Serial.print(rc);
  Serial.print("  TEC=");    Serial.print(CAN.errorCountTX());
  Serial.print("  REC=");    Serial.print(CAN.errorCountRX());
  Serial.print("  EFLG=0x"); Serial.println(CAN.getError(), HEX);

  if (LOOPBACK_TEST && CAN.checkReceive() == CAN_MSGAVAIL) {
    unsigned long id; byte len; byte buf[8];
    CAN.readMsgBuf(&id, &len, buf);
    Serial.print("  looped back, id=0x"); Serial.println(id, HEX);
  }
  delay(1000);
}