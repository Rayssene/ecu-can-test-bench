"""Decode CAN frames of the test bench with the DBC file (can/ecu.dbc).

Shows how a tool like Vector CANalyzer turns raw bytes into named signals.
The example frames are the ones the gateway and the ECU really exchange.

Usage:  python tools/decode_frames.py
"""
from pathlib import Path

import cantools

DBC = Path(__file__).resolve().parents[1] / "can" / "ecu.dbc"

# (CAN ID, data bytes, what happens)
FRAMES = [
    (0x100, bytes([0x01]),             "Tester asks for the temperature"),
    (0x200, bytes([0x41, 0x00, 0x41]), "ECU answers: OK, 25 degC"),
    (0x100, bytes([0x02, 0x82]),       "Tester sets 90 degC"),
    (0x200, bytes([0x42, 0x00, 0x82]), "ECU confirms 90 degC"),
    (0x100, bytes([0x02, 0xBF]),       "Tester tries 151 degC"),
    (0x200, bytes([0x42, 0x02]),       "ECU rejects: INVALID_VALUE"),
    (0x100, bytes([0x04]),             "Tester asks for status"),
    (0x200, bytes([0x44, 0x00, 0xBE, 0x01]), "ECU: 150 degC, sensor fault active"),
]


def main() -> None:
    db = cantools.database.load_file(DBC)
    for can_id, data, what in FRAMES:
        msg = db.get_message_by_frame_id(can_id)
        signals = msg.decode(data, decode_choices=True, allow_truncated=True)
        shown = ", ".join(f"{k}={v}" for k, v in signals.items())
        print(f"0x{can_id:03X}  [{data.hex(' ').upper():<11}]  {msg.name:<8}  {shown}")
        print(f"       -> {what}")


if __name__ == "__main__":
    main()
