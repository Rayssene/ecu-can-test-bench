# Automotive ECU Test Bench – CAN Communication & Automated Validation

A low-cost hardware test bench that mirrors the automotive ECU validation workflow: a simulated engine ECU and a diagnostic gateway communicate over a real CAN bus (500 kbit/s), and a Python test runner executes requirement-based tests, including fault injection, and writes a CSV test report.

**Result of the latest run: 19 / 19 tests passed, average response time 5.0 ms (max 6.1 ms, requirement < 100 ms). A bus disconnection was detected in 6.8 ms.**

## The project in 30 seconds

A car contains dozens of small computers called **ECUs** (engine, brakes, airbag…) that talk to each other over two shared wires, the **CAN bus**. Before an ECU goes into a car, engineers test it automatically.

This project does the same on a small scale:

1. One Arduino plays an **engine ECU** that knows a temperature.
2. A second Arduino plays the **tester**. It asks the ECU questions over a real CAN bus, like *"what is your temperature?"*
3. A **Python script** runs 19 tests by itself: normal values, forbidden values, a broken sensor, even a cable unplugged on purpose. It checks every answer and writes PASS or FAIL into a report.
4. The bus didn't work at first. The cause was missing termination resistors, found step by step using the chip's own error counters.

![The real test bench](docs/setup_photo.png)

![Architecture](docs/architecture.png)

---

## How it works

| Role | Hardware | Job |
|---|---|---|
| Test runner | PC, Python 3 + pyserial | Sends commands, compares actual vs. expected answers, measures response time, writes a CSV report |
| Diagnostic gateway (tester) | Arduino Uno (AZ-Delivery) + MCP2515/TJA1050 module | Translates text commands from USB serial into CAN requests and prints the ECU's answers |
| Device under test (ECU) | Arduino Uno (Miuzel) + MCP2515/TJA1050 module | Simulated engine ECU: stores a temperature and a sensor-fault flag, answers CAN requests |

Data path: `PC → USB → gateway → MCP2515 (SPI) → TJA1050 → CAN-H/CAN-L → ECU`, and back the same way.

![Labeled hardware](docs/hardware_labeled.png)

## Hardware

- 2 × Arduino Uno R3 compatible boards
- 2 × MCP2515 CAN controller modules with TJA1050 transceiver, 8 MHz crystal
- CAN-H/CAN-L twisted pair, common GND between both boards
- 120 Ω termination enabled on **both** modules (J1 bridged → 60 Ω across the bus)

| MCP2515 module | Arduino Uno |
|---|---|
| VCC | 5V (the TJA1050 needs 5 V) |
| GND | GND |
| SCK | D13 |
| SI (MOSI) | D11 |
| SO (MISO) | D12 |
| CS | D10 |
| INT | D2 |

## CAN protocol

The protocol borrows conventions from OBD-II / UDS diagnostics.

| | CAN ID | Byte 0 | Following bytes |
|---|---|---|---|
| Request (gateway → ECU) | `0x100` | Service ID | Parameter (if any) |
| Response (ECU → gateway) | `0x200` | Service ID + `0x40` (positive response) | Status, then data |

| Service | Request | Positive response | Error responses |
|---|---|---|---|
| `0x01` Read temperature | `[01]` | `[41 00 T]` | `[41 01]` sensor fault |
| `0x02` Set temperature | `[02 T]` | `[42 00 T]` | `[42 02]` value outside −40…150 °C |
| `0x03` Set sensor fault | `[03 0/1]` | `[43 00 0/1]` | `[43 02]` invalid value |
| `0x04` Status | `[04]` | `[44 00 T F]` | – |

Status codes: `00` OK, `01` sensor fault, `02` invalid value, `7F` unknown service.
Temperature encoding as in OBD coolant temperature: `T = °C + 40` (−40…215 °C fits in one byte).

![Protocol sequence](docs/can_protocol.png)

## Test specification

| Requirement | Description | Test cases |
|---|---|---|
| REQ-01 | The ECU reports its temperature on request | TC03, TC05 |
| REQ-02 | The ECU accepts temperatures from −40 °C to 150 °C | TC04, TC06, TC07 |
| REQ-03 | The ECU rejects temperatures outside −40…150 °C | TC08, TC09 |
| REQ-04 | The gateway rejects malformed input before it reaches the bus | TC10, TC17 |
| REQ-05 | With an active sensor fault, the ECU reports the fault instead of a value | TC11, TC12, TC13 |
| REQ-06 | Normal operation resumes after the fault is cleared | TC14, TC15 |
| REQ-07 | Unknown commands are rejected | TC16 |
| REQ-08 | Loss of the CAN bus is detected by the tester | TC18 |
| REQ-09 | Communication recovers after reconnection; the ECU keeps its data | TC19 |
| REQ-10 | Every answer arrives within 100 ms | all tests except TC18 |

TC01 and TC02 are preconditions that put the ECU into a known state (no fault, 25 °C) before testing.

## Results

Latest run (`results/can_report_2026-12-13_04-34-41.csv`):

| Test | Description | Result | Response time |
|---|---|---|---|
| TC01 | Precondition: clear sensor fault | PASS | 6.0 ms |
| TC02 | Precondition: set default temperature | PASS | 4.8 ms |
| TC03 | Read default temperature | PASS | 4.3 ms |
| TC04 | Set temperature to 90 °C | PASS | 4.9 ms |
| TC05 | Read back new temperature | PASS | 4.0 ms |
| TC06 | Lower limit −40 °C is accepted | PASS | 4.9 ms |
| TC07 | Upper limit 150 °C is accepted | PASS | 4.8 ms |
| TC08 | 151 °C is rejected by the ECU | PASS | 5.7 ms |
| TC09 | 200 °C is rejected by the ECU | PASS | 5.6 ms |
| TC10 | Text value is rejected by the gateway | PASS | 4.9 ms |
| TC11 | Activate simulated sensor fault | PASS | 6.1 ms |
| TC12 | Reading with sensor fault reports fault | PASS | 5.1 ms |
| TC13 | Status shows temperature and fault | PASS | 4.7 ms |
| TC14 | Clear sensor fault | PASS | 6.0 ms |
| TC15 | Reading works again after fault cleared | PASS | 4.4 ms |
| TC16 | Unknown command is rejected | PASS | 4.2 ms |
| TC17 | Invalid fault value is rejected | PASS | 5.5 ms |
| TC18 | Bus disconnected: error is detected (fault injection) | PASS | 6.8 ms |
| TC19 | Recovery after reconnect, ECU kept its data | PASS | 4.7 ms |

**19 PASS / 0 FAIL** · average 5.0 ms · max 6.1 ms (response times measured end-to-end from the PC: USB + CAN round trip).

## How to run

1. Install the Arduino library **mcp_can** by Cory J. Fowler (v1.5.1).
2. Upload `firmware/can_ecu` to the ECU board and `firmware/can_gateway` to the gateway board.
3. Install Python dependencies: `pip install -r tests/requirements.txt`
4. Close the Serial Monitor of the gateway port, then run:

```bash
python tests/can_test_runner.py --port COM6          # 17 automatic tests
python tests/can_test_runner.py --port COM6 --fault  # + guided fault injection (TC18, TC19)
```

Manual testing is also possible: open the gateway's Serial Monitor (115200 baud, "New Line") and type `READ_TEMP`, `SET_TEMP 90`, `SET_SENSOR_FAULT 1`, `STATUS` or `HELP`.

`firmware/bring_up` contains the first sketches used to bring up the bus (a sender with a loopback self-test option, and a receiver).

## Test management and tooling

Besides the test runner, the repo contains the documents and tools of a small test process:

| File | What it is |
| --- | --- |
| [`docs/test_specification.md`](docs/test_specification.md) | Test specification: scope, test environment, approach, entry/exit criteria and all 19 test cases with requirement, precondition, input and expected result |
| [`tests/requirements.csv`](tests/requirements.csv) | The 10 requirements and the test cases that verify them (single source for traceability) |
| [`tools/make_report.py`](tools/make_report.py) | Turns every result CSV into an HTML report: requirement coverage, response-time chart, run history |
| [`can/ecu.dbc`](can/ecu.dbc) | CAN database (Vector DBC format) describing the request and response frames and their signals |
| [`tools/decode_frames.py`](tools/decode_frames.py) | Decodes raw CAN frames into named signals with the DBC file, like a bus analyser does |

```bash
python tools/make_report.py     # -> docs/test_report.html
python tools/decode_frames.py   # decode example frames with can/ecu.dbc
```

![HTML test report: requirement coverage](docs/test_report.png)

Example of the DBC decoding:

```
0x100  [02 BF      ]  Request   ServiceId=SET_TEMP, SetTemperature=151
0x200  [42 02      ]  Response  ResponseId=SET_TEMP_RESP, ResponseStatus=INVALID_VALUE
0x100  [04         ]  Request   ServiceId=STATUS
0x200  [44 00 BE 01]  Response  ResponseId=STATUS_RESP, ResponseStatus=OK, StatusTemperature=150, StatusSensorFault=1
```

## Debugging lessons

During bring-up the sender always reported `Send failed`. The fault was isolated step by step:

![Debugging path](docs/debugging_path.png)

1. **No acknowledge:** the receiver was still in loopback mode (`mcp_can` leaves the chip in loopback after `begin()`), so it never acknowledged frames. Fixed with `setMode(MCP_NORMAL)`.
2. **Error counters:** the sender then showed `TEC = 0`, `REC = 135` (error passive): it saw a disturbed bus and never got to transmit.
3. **Isolation:** a loopback self-test passed, so the microcontroller, SPI and CAN controller were fine. Each node tested alone showed the same errors, so the problem was on the bus side and common to both modules.
4. **Root cause:** no bus termination. The 120 Ω resistors are only active when the J1 pins are bridged, and they weren't.
5. **Verification:** after bridging J1 on both modules, every frame was acknowledged and the error counters stayed at 0.

## Limitations and next steps

- A student test bench that mirrors the industry workflow; production validation uses tools like Vector CANoe and HIL systems with real ECUs.
- Fault injection is manual (unplugging CAN-H). A relay or MOSFET controlled by the test runner would make it fully automatic.
- Possible extensions: a DBC file with `python-can`/`cantools`, cyclic messages with an alive counter and timeout monitoring, a CAN-USB adapter to log the bus directly.

## Author

Mohamed Rayssene Jemli, Mechatronics student at Hochschule München
