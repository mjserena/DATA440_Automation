import json
from pathlib import Path

from ber_tlv.tlv import Tlv
from src.tlv_decoder import find_tag
    
def list_logs():
    filenames = []

    files = sorted(Path("logs").glob("*.jsonl"))

    for file in files:
        filenames.append(file.name)
    print(f"filenames {filenames}")
    return filenames


def read_log(filename):
    records = []

    with open(Path("logs") / filename, "r") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))

    return records

def get_exchange_name(transmit):
    command = bytes.fromhex(transmit)

    if command[:4] == bytes.fromhex("00 A4 04 00"):
        data_length = command[4]
        application = command[5:5 + data_length]

        if application == b"2PAY.SYS.DDF01":
            return "SELECT PPSE"

        return "SELECT AID"

    if command[:4] == bytes.fromhex("80 A8 00 00"):
        return "GET PROCESSING OPTIONS"

    if command[:2] == bytes.fromhex("00 B2"):
        return "READ RECORD"

    return "Other command"

def build_exchanges(records):
    exchanges = []
    command = None

    for record in records:
        if record.get("type") == "command":
            command = record

        elif record.get("type") == "response" and command is not None:
            exchange = {
                "name": get_exchange_name(command.get("transmit", "")),
                "command_ts": command.get("ts", ""),
                "response_ts": record.get("ts", ""),
                "transmit": command.get("transmit", ""),
                "receive": record.get("received", record.get("response", "")),
                "sw1": record.get("sw1", ""),
                "sw2": record.get("sw2", ""),
            }
            exchanges.append(exchange)
            command = None

    return exchanges

def get_application_label(records):
    """Return the first successfully selected application's label."""
    for step in build_workflow(records):
        if step.get("kind") != "exchange":
            continue

        exchange = step["exchange"]
        if exchange.get("name") != "SELECT AID":
            continue

        status = (
            int(exchange["sw1"], 16),
            int(exchange["sw2"], 16),
        )
        if status != (0x90, 0x00):
            continue

        items = Tlv.parse(bytes.fromhex(exchange["receive"]))
        label = find_tag(items, 0x50)

        if label:
            return label.decode("ascii", errors="replace").strip()

    return None

def build_workflow(records):
    """Combine recorded card events and completed exchanges in time order."""
    steps = [
        {
            "kind": "exchange",
            "name": exchange["name"],
            "ts": exchange["command_ts"],
            "exchange": exchange,
        }
        for exchange in build_exchanges(records)
    ]
    card_step = None
    for record in records:
        if record.get("type") == "event":
            message = record.get("message", "")
            if message == "Card detected":
                card_step = {
                    "kind": "event",
                    "name": "Card detected",
                    "ts": record.get("ts", ""),
                    "message": "The reader detected a card.",
                }
                steps.append(card_step)
            if "card_ATR" in record:
                if card_step is None:
                    card_step = {
                        "kind": "event",
                        "ts": record.get("ts", ""),
                    }
                    steps.append(card_step)
                card_step.update({
                    "name": "Card detected / ATR reported",
                    "message": (
                        "The reader reported the card's Answer To Reset (ATR)."
                    ),
                    "atr": record["card_ATR"],
                })
            if message in ("Program ended", "Session completed"):
                steps.append({
                    "kind": "event",
                    "name": "Session completed",
                    "ts": record.get("ts", ""),
                    "message": "The recording contains a session-end event.",
                })
    return sorted(steps, key=lambda step: step["ts"])
