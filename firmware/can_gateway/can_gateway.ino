#include <SPI.h>
#include <mcp_can.h>

MCP_CAN CAN(10);

const unsigned long REQ_ID     = 0x100;
const unsigned long RESP_ID    = 0x200;
const unsigned long TIMEOUT_MS = 200;

const byte SVC_READ_TEMP = 0x01;
const byte SVC_SET_TEMP  = 0x02;
const byte SVC_SET_FAULT = 0x03;
const byte SVC_STATUS    = 0x04;

const byte ST_OK              = 0x00;
const byte ST_SENSOR_FAULT    = 0x01;
const byte ST_INVALID_VALUE   = 0x02;
const byte ST_UNKNOWN_SERVICE = 0x7F;

void setup() {
  Serial.begin(115200);
  while (CAN.begin(MCP_ANY, CAN_500KBPS, MCP_8MHZ) != CAN_OK) {
    Serial.println("ERROR CAN_INIT");
    delay(500);
  }
  CAN.setMode(MCP_NORMAL);
  Serial.println("GATEWAY READY");
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.length() > 0) handleCommand(line);
  }
}

bool parseInteger(const String &s, long &out) {
  if (s.length() == 0 || s.length() > 5) return false;
  unsigned int start = (s[0] == '-') ? 1 : 0;
  if (start == s.length()) return false;
  for (unsigned int i = start; i < s.length(); i++) {
    if (!isDigit(s[i])) return false;
  }
  out = s.toInt();
  return true;
}

void handleCommand(String cmd) {
  cmd.toUpperCase();
  byte req[8] = {0};
  byte reqLen = 1;

  if (cmd == "HELP") {
    Serial.println("Commands: READ_TEMP | SET_TEMP <v> | SET_SENSOR_FAULT 0/1 | STATUS");
    return;
  } else if (cmd == "READ_TEMP") {
    req[0] = SVC_READ_TEMP;
  } else if (cmd == "STATUS") {
    req[0] = SVC_STATUS;
  } else if (cmd.startsWith("SET_TEMP ")) {
    String arg = cmd.substring(9); arg.trim();
    long v;
    if (!parseInteger(arg, v) || v < -40 || v > 215) {
      Serial.println("ERROR INVALID_INPUT");
      return;
    }
    req[0] = SVC_SET_TEMP; req[1] = (byte)(v + 40); reqLen = 2;
  } else if (cmd.startsWith("SET_SENSOR_FAULT ")) {
    String arg = cmd.substring(17); arg.trim();
    if (arg != "0" && arg != "1") {
      Serial.println("ERROR INVALID_INPUT");
      return;
    }
    req[0] = SVC_SET_FAULT; req[1] = (arg == "1") ? 1 : 0; reqLen = 2;
  } else {
    Serial.println("ERROR UNKNOWN_COMMAND");
    return;
  }

  sendAndPrint(req, reqLen);
}

void sendAndPrint(byte *req, byte len) {
  unsigned long id; byte l; byte b[8];

  while (CAN.checkReceive() == CAN_MSGAVAIL) {
    CAN.readMsgBuf(&id, &l, b);
  }

  if (CAN.sendMsgBuf(REQ_ID, 0, len, req) != CAN_OK) {
    Serial.println("ERROR CAN_SEND");
    return;
  }

  unsigned long t0 = millis();
  while (millis() - t0 < TIMEOUT_MS) {
    if (CAN.checkReceive() == CAN_MSGAVAIL) {
      CAN.readMsgBuf(&id, &l, b);
      if (id == RESP_ID && l >= 2 && b[0] == (req[0] | 0x40)) {
        printResponse(b, l);
        return;
      }
    }
  }
  Serial.println("ERROR TIMEOUT");
}

void printResponse(byte *b, byte len) {
  byte status = b[1];
  if (status == ST_SENSOR_FAULT)    { Serial.println("ERROR SENSOR_FAULT");    return; }
  if (status == ST_INVALID_VALUE)   { Serial.println("ERROR INVALID_VALUE");   return; }
  if (status == ST_UNKNOWN_SERVICE) { Serial.println("ERROR UNKNOWN_SERVICE"); return; }
  if (status != ST_OK)              { Serial.println("ERROR UNEXPECTED_STATUS"); return; }

  if (b[0] == 0x41 && len >= 3) {
    Serial.print("TEMP="); Serial.println((int)b[2] - 40);
  } else if (b[0] == 0x42 && len >= 3) {
    Serial.print("OK TEMP="); Serial.println((int)b[2] - 40);
  } else if (b[0] == 0x43 && len >= 3) {
    Serial.print("OK SENSOR_FAULT="); Serial.println(b[2]);
  } else if (b[0] == 0x44 && len >= 4) {
    Serial.print("STATUS TEMP="); Serial.print((int)b[2] - 40);
    Serial.print(" SENSOR_FAULT="); Serial.println(b[3]);
  } else {
    Serial.println("ERROR BAD_RESPONSE");
  }
}