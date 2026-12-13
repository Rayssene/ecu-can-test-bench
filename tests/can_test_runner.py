"""
CAN ECU Test Runner
Sends commands to the CAN gateway (AZ-Delivery) over USB serial,
the gateway forwards them over CAN to the ECU simulator (Miuzel),
and this script checks every answer against the expected result.

Usage:
    python can_test_runner.py            -> automatic tests only
    python can_test_runner.py --fault    -> also the manual fault-injection tests
    python can_test_runner.py --port COM7
"""

import argparse
import csv
import os
import time
from datetime import datetime

import serial

BAUD = 115200
MAX_RESPONSE_MS = 100          # requirement: the ECU must answer within 100 ms

# (test id, description, command, expected answer, check response time?)
TESTS = [
    ("TC01", "Precondition: clear sensor fault",        "SET_SENSOR_FAULT 0", "OK SENSOR_FAULT=0", True),
    ("TC02", "Precondition: set default temperature",   "SET_TEMP 25",        "OK TEMP=25",        True),
    ("TC03", "Read default temperature",                "READ_TEMP",          "TEMP=25",           True),
    ("TC04", "Set temperature to 90 °C",                "SET_TEMP 90",        "OK TEMP=90",        True),
    ("TC05", "Read back new temperature",               "READ_TEMP",          "TEMP=90",           True),
    ("TC06", "Lower limit -40 °C is accepted",          "SET_TEMP -40",       "OK TEMP=-40",       True),
    ("TC07", "Upper limit 150 °C is accepted",          "SET_TEMP 150",       "OK TEMP=150",       True),
    ("TC08", "151 °C is rejected by the ECU",           "SET_TEMP 151",       "ERROR INVALID_VALUE", True),
    ("TC09", "200 °C is rejected by the ECU",           "SET_TEMP 200",       "ERROR INVALID_VALUE", True),
    ("TC10", "Text value is rejected by the gateway",   "SET_TEMP abc",       "ERROR INVALID_INPUT", True),
    ("TC11", "Activate simulated sensor fault",         "SET_SENSOR_FAULT 1", "OK SENSOR_FAULT=1", True),
    ("TC12", "Reading with sensor fault reports fault", "READ_TEMP",          "ERROR SENSOR_FAULT", True),
    ("TC13", "Status shows temperature and fault",      "STATUS",             "STATUS TEMP=150 SENSOR_FAULT=1", True),
    ("TC14", "Clear sensor fault",                      "SET_SENSOR_FAULT 0", "OK SENSOR_FAULT=0", True),
    ("TC15", "Reading works again after fault cleared", "READ_TEMP",          "TEMP=150",          True),
    ("TC16", "Unknown command is rejected",             "FOO",                "ERROR UNKNOWN_COMMAND", True),
    ("TC17", "Invalid fault value is rejected",         "SET_SENSOR_FAULT 5", "ERROR INVALID_INPUT", True),
]


def wait_for_ready(ser, timeout_s=6):
    """Opening the port resets the Arduino: wait until it prints GATEWAY READY."""
    end = time.time() + timeout_s
    while time.time() < end:
        line = ser.readline().decode(errors="replace").strip()
        if line == "GATEWAY READY":
            return True
    return False


def send(ser, command):
    """Send one command, return (answer, response time in ms)."""
    ser.reset_input_buffer()
    t0 = time.perf_counter()
    ser.write((command + "\n").encode())
    answer = ser.readline().decode(errors="replace").strip()
    ms = (time.perf_counter() - t0) * 1000
    return answer, ms


def run_test(ser, test, results):
    tid, desc, cmd, expected, check_time = test
    actual, ms = send(ser, cmd)
    ok = (actual == expected)
    note = ""
    if ok and check_time and ms > MAX_RESPONSE_MS:
        ok = False
        note = f"too slow (> {MAX_RESPONSE_MS} ms)"
    verdict = "PASS" if ok else "FAIL"
    print(f"{tid}  {desc:<42} {verdict:<4}  {ms:6.1f} ms   {note or ('got: ' + actual if not ok else '')}")
    results.append({"test_id": tid, "description": desc, "command": cmd, "expected": expected,
                    "actual": actual, "result": verdict, "response_ms": f"{ms:.1f}",
                    "note": note, "timestamp": datetime.now().isoformat(timespec="seconds")})


def fault_tests(ser, results):
    print("\n--- Fault injection (manual steps) ---")
    input(">>> Unplug the CAN-H wire, then press Enter...")
    run_test(ser, ("TC18", "Bus disconnected: error is detected", "READ_TEMP", "ERROR CAN_SEND", False), results)

    input(">>> Plug CAN-H back in, then press Enter...")
    print("    Restarting the gateway (like pressing RESET)...")
    ser.dtr = False; time.sleep(0.2); ser.dtr = True
    if not wait_for_ready(ser):
        print("    Gateway did not restart!")
    run_test(ser, ("TC19", "Recovery after reconnect, ECU kept its data", "READ_TEMP", "TEMP=150", True), results)


def save_csv(results):
    os.makedirs("results", exist_ok=True)
    name = os.path.join("results", f"can_report_{datetime.now():%Y-%m-%d_%H-%M-%S}.csv")
    with open(name, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(results)
    return name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM6")
    ap.add_argument("--fault", action="store_true", help="also run the manual fault-injection tests")
    args = ap.parse_args()

    with serial.Serial(args.port, BAUD, timeout=2) as ser:
        print(f"Connecting to gateway on {args.port}...")
        if not wait_for_ready(ser):
            print("No 'GATEWAY READY' received. Check the port and that can_gateway is uploaded.")
            return
        print("Gateway ready.\n")

        results = []
        for test in TESTS:
            run_test(ser, test, results)
        if args.fault:
            fault_tests(ser, results)

    passed = sum(r["result"] == "PASS" for r in results)
    failed = len(results) - passed
    times = [float(r["response_ms"]) for r in results if r["result"] == "PASS" and r["test_id"] != "TC18"]
    print("\n" + "-" * 70)
    print(f"{passed} PASS / {failed} FAIL")
    if times:
        print(f"Response time: average {sum(times)/len(times):.1f} ms, max {max(times):.1f} ms")
    print(f"Report saved: {save_csv(results)}")


if __name__ == "__main__":
    main()
