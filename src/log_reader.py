import json
from pathlib import Path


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