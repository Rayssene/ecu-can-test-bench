#include <SPI.h>
#include <mcp_can.h>

MCP_CAN CAN(10);

const unsigned long REQ_ID  = 0x100;
const unsigned long RESP_ID = 0x200;

const byte SVC_READ_TEMP = 0x01;
const byte SVC_SET_TEMP  = 0x02;
const byte SVC_SET_FAULT = 0x03;
const byte SVC_STATUS    = 0x04;

const byte ST_OK              = 0x00;
const byte ST_SENSOR_FAULT    = 0x01;
const byte ST_INVALID_VALUE   = 0x02;
const byte ST_UNKNOWN_SERVICE = 0x7F;

int  temperature = 25;
bool sensorFault = false;

void setup() {
  Serial.begin(115200);
  while (CAN.begin(MCP_ANY, CAN_500KBPS, MCP_8MHZ) != CAN_OK) {
    Serial.println("ERROR CAN_INIT");
    delay(500);
  }
  CAN.setMode(MCP_NORMAL);
  Serial.println("ECU READY");
}

void loop() {
  if (CAN.checkReceive() != CAN_MSGAVAIL) return;

  unsigned long id; byte len; byte req[8];
  CAN.readMsgBuf(&id, &len, req);
  if (id != REQ_ID || len < 1) return;

  byte resp[8] = {0};
  byte respLen = 2;
  resp[0] = req[0] | 0x40;
  resp[1] = ST_OK;

  switch (req[0]) {
    case SVC_READ_TEMP:
      if (sensorFault) {
        resp[1] = ST_SENSOR_FAULT;
      } else {
        resp[2] = temperature + 40; respLen = 3;
      }
      break;

    case SVC_SET_TEMP: {
      if (len < 2) { resp[1] = ST_INVALID_VALUE; break; }
      int v = (int)req[1] - 40;
      if (v < -40 || v > 150) {
        resp[1] = ST_INVALID_VALUE;
      } else {
        temperature = v;
        resp[2] = temperature + 40; respLen = 3;
      }
      break;
    }

    case SVC_SET_FAULT:
      if (len < 2 || req[1] > 1) { resp[1] = ST_INVALID_VALUE; break; }
      sensorFault = (req[1] == 1);
      resp[2] = sensorFault ? 1 : 0; respLen = 3;
      break;

    case SVC_STATUS:
      resp[2] = temperature + 40;
      resp[3] = sensorFault ? 1 : 0;
      respLen = 4;
      break;

    default:
      resp[1] = ST_UNKNOWN_SERVICE;
  }

  CAN.sendMsgBuf(RESP_ID, 0, respLen, resp);

  Serial.print("REQ svc=0x"); Serial.print(req[0], HEX);
  Serial.print(" -> status=0x"); Serial.println(resp[1], HEX);
}