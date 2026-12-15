# Test specification – CAN ECU test bench

Version 1.0 · test object: firmware `can_ecu` (ECU simulator) and `can_gateway` (tester/gateway) · requirements: [`tests/requirements.csv`](../tests/requirements.csv)

## 1. Scope and test object

The test bench verifies a simulated engine ECU that reports a temperature over CAN (request ID 0x100, response ID 0x200, 500 kbit/s; signals defined in [`can/ecu.dbc`](../can/ecu.dbc)). The gateway receives text commands over USB serial and translates them into CAN requests.

## 2. Test environment

| Item | Details |
| --- | --- |
| ECU simulator | Arduino Uno + MCP2515/TJA1050, firmware `firmware/can_ecu` |
| Tester / gateway | Arduino Uno + MCP2515/TJA1050, firmware `firmware/can_gateway`, USB serial 115200 baud |
| Bus | CAN, 500 kbit/s, 120 Ω termination at both ends |
| Test automation | `tests/can_test_runner.py` (Python, pyserial) |
| Reporting | CSV per run in `results/`, HTML report via `tools/make_report.py` |

## 3. Test approach

- **Requirement-based:** every requirement has at least one test case; coverage is checked in the HTML report.
- **Test types:** functional, boundary values (-40 °C / 150 °C / 151 °C), negative tests (invalid input, unknown commands), fault handling (simulated sensor fault), fault injection (bus disconnected) and timing (< 100 ms).
- **Order:** TC01–TC02 bring the ECU into a known state (no fault, 25 °C). The test cases build on each other and run in the order listed.
- **Automatic vs. manual:** TC01–TC17 run fully automatically. TC18–TC19 need a manual step (unplug / replug CAN-H), guided by the runner (`--fault`).

## 4. Entry and exit criteria

- **Entry:** both boards flashed, bus terminated, gateway prints `GATEWAY READY`.
- **Exit:** all test cases executed; a requirement is met when all its test cases pass. Any FAIL is analysed and documented before the next run.

## 5. Test cases

| ID | Requirement | Description | Precondition | Input (command) | Expected result |
| --- | --- | --- | --- | --- | --- |
| TC01 | precondition, REQ-10 | Precondition: clear sensor fault | State left by the previous test case | `SET_SENSOR_FAULT 0` | `OK SENSOR_FAULT=0` within 100 ms |
| TC02 | precondition, REQ-10 | Precondition: set default temperature | State left by the previous test case | `SET_TEMP 25` | `OK TEMP=25` within 100 ms |
| TC03 | REQ-01, REQ-10 | Read default temperature | State left by the previous test case | `READ_TEMP` | `TEMP=25` within 100 ms |
| TC04 | REQ-02, REQ-10 | Set temperature to 90 °C | State left by the previous test case | `SET_TEMP 90` | `OK TEMP=90` within 100 ms |
| TC05 | REQ-01, REQ-10 | Read back new temperature | State left by the previous test case | `READ_TEMP` | `TEMP=90` within 100 ms |
| TC06 | REQ-02, REQ-10 | Lower limit -40 °C is accepted | State left by the previous test case | `SET_TEMP -40` | `OK TEMP=-40` within 100 ms |
| TC07 | REQ-02, REQ-10 | Upper limit 150 °C is accepted | State left by the previous test case | `SET_TEMP 150` | `OK TEMP=150` within 100 ms |
| TC08 | REQ-03, REQ-10 | 151 °C is rejected by the ECU | State left by the previous test case | `SET_TEMP 151` | `ERROR INVALID_VALUE` within 100 ms |
| TC09 | REQ-03, REQ-10 | 200 °C is rejected by the ECU | State left by the previous test case | `SET_TEMP 200` | `ERROR INVALID_VALUE` within 100 ms |
| TC10 | REQ-04, REQ-10 | Text value is rejected by the gateway | State left by the previous test case | `SET_TEMP abc` | `ERROR INVALID_INPUT` within 100 ms |
| TC11 | REQ-05, REQ-10 | Activate simulated sensor fault | State left by the previous test case | `SET_SENSOR_FAULT 1` | `OK SENSOR_FAULT=1` within 100 ms |
| TC12 | REQ-05, REQ-10 | Reading with sensor fault reports fault | State left by the previous test case | `READ_TEMP` | `ERROR SENSOR_FAULT` within 100 ms |
| TC13 | REQ-05, REQ-10 | Status shows temperature and fault | State left by the previous test case | `STATUS` | `STATUS TEMP=150 SENSOR_FAULT=1` within 100 ms |
| TC14 | REQ-06, REQ-10 | Clear sensor fault | State left by the previous test case | `SET_SENSOR_FAULT 0` | `OK SENSOR_FAULT=0` within 100 ms |
| TC15 | REQ-06, REQ-10 | Reading works again after fault cleared | State left by the previous test case | `READ_TEMP` | `TEMP=150` within 100 ms |
| TC16 | REQ-07, REQ-10 | Unknown command is rejected | State left by the previous test case | `FOO` | `ERROR UNKNOWN_COMMAND` within 100 ms |
| TC17 | REQ-04, REQ-10 | Invalid fault value is rejected | State left by the previous test case | `SET_SENSOR_FAULT 5` | `ERROR INVALID_INPUT` within 100 ms |
| TC18 | REQ-08 | Bus disconnected: error is detected | CAN-H wire unplugged by the tester (manual step) | `READ_TEMP` | `ERROR CAN_SEND` |
| TC19 | REQ-09, REQ-10 | Recovery after reconnect, ECU kept its data | CAN-H plugged back in, gateway restarted | `READ_TEMP` | `TEMP=150` within 100 ms |

## 6. Reporting

Each run writes `results/can_report_<date>.csv` (expected vs. actual, verdict, response time). `python tools/make_report.py` turns all runs into `docs/test_report.html` with requirement coverage, a response-time chart and the run history.
