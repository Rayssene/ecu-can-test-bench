#include <SPI.h>
#include <mcp_can.h>

MCP_CAN CAN(10);   // CS sur D10

void setup() {
  Serial.begin(115200);
  Serial.println("CAN RECEIVER STARTING");

  while (CAN.begin(MCP_ANY, CAN_500KBPS, MCP_8MHZ) != CAN_OK) {
    Serial.println("Init failed, retrying");
    delay(500);
  }
  CAN.setMode(MCP_NORMAL);          // indispensable pour participer au bus
  Serial.println("RECEIVER READY (NORMAL)");
}

void loop() {
  if (CAN.checkReceive() == CAN_MSGAVAIL) {
    unsigned long id;
    byte len;
    byte buf[8];
    CAN.readMsgBuf(&id, &len, buf);

    Serial.print("ID=0x"); Serial.print(id, HEX);
    Serial.print("  LEN="); Serial.print(len);
    Serial.print("  DATA=");
    for (byte i = 0; i < len; i++) Serial.print((char)buf[i]);
    Serial.println();
  }
}