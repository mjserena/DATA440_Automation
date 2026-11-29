# DATA 440: Automation & Workflows

Coursework and projects for DATA440-14-F26 at William & Mary.

## Environment

This repository uses `uv` for Python package and environment management and requires Python 3.12 or later. Run the following commands from the repository root—the directory containing `app.py` and `pyproject.toml`.

Install or synchronize the project environment:

```bash
uv sync
```

To launch JupyterLab for notebook development:

```bash
uv run jupyter lab
```

The Smart-Card Explorer uses Dash for its browser interface, `pyscard` for reader communication, and `ber-tlv` for TLV parsing. Additional coursework and notebook dependencies are defined in `pyproject.toml` and resolved in `uv.lock`.

# Smart-Card Explorer

## Overview

Smart-Card Explorer is a Python application developed for the DATA 440 Automation and Workflow final project at William & Mary. It records communication between a smart-card reader and a contactless payment card, then presents the saved interaction in a Dash interface.

Recording and viewing are separate operations:

- `src/card_reader.py` communicates with the connected reader and writes a interaction log.
- `app.py` displays existing logs, individual APDU commands and responses, and decoded data. It does not start a recording or control the reader.

The program supplies example terminal values to the card. It is an exploration tool, not a complete merchant payment terminal; it does not submit transactions to a bank or payment processor.

## Create a New Interaction

1. Connect a compatible smart-card reader that is available through the system's PC/SC support. Install the reader manufacturer's driver if your system requires one.
2. From the repository root, start the recorder:

   ```bash
   uv run python -m src.card_reader
   ```

3. Check the printed list of readers and the selected reader. The current script automatically selects the first reader (`reader_index = 0`); it does not prompt for a reader selection. If several readers or interfaces are listed, check that the selected one supports contactless cards.
4. Present the card or payment device to the selected reader and keep it in place while commands are exchanged. The script waits up to five minutes for detection.
5. Let the script finish. It writes events, commands, responses, and status words to a new file in `logs/`. On normal completion, it writes a `Program ended` event.

Run the command again to create another recording. No interaction description or card-type entry is required.

Use `-m src.card_reader`, rather than `python src/card_reader.py`, so Python can resolve the script's `src` package imports. Running from the repository root also ensures that the recorder and Explorer use the same `logs/` directory.

## Open Smart-Card Explorer

From the repository root:

```bash
uv run python app.py
```

Once the server starts, open [Smart-Card Explorer](http://127.0.0.1:8050) in your browser, or use the address printed in the terminal.

Select a recording in the **Logs** tab, then explore it using the other tabs:

| Tab | Contents |
|---|---|
| Communication | Recorded events and APDU exchanges, including decoded SELECT and GET PROCESSING OPTIONS information. |
| Card Data | Decoded Track 2 Equivalent Data (tag `57`) when found by the current display logic, including masked account number, expiration, and service code. |
| Reader | Recorded reader information, card ATR, and interaction details. |
| Logs | Log selection and the original recorded events, commands, responses, and status words. |

The log dropdown always shows the filename. When a successful SELECT AID response contains an Application Label (tag `50`), the dropdown appends that label, for example `filename.jsonl — VISA CREDIT`. This changes only the displayed text; the actual filename stays unchanged. The label identifies the selected application and does not reliably distinguish a physical card from a mobile wallet.

To create a recording while Explorer is running, use a second terminal for `uv run python -m src.card_reader`. After recording finishes, refresh the browser page to rebuild the log list and select the new file.

Press **Ctrl+C** in the server terminal to stop Explorer. Viewing saved recordings does not require a connected reader.

## interaction Logs

Logs use JSON Lines (`.jsonl`): each line is a separate JSON record. Records include a timestamp, a type (`event`, `command`, `response`, or `error`), and the relevant data.

The recorder names files using:

```text
logs/log_YYYYDDD_HHMMSS.jsonl
```

`YYYY` is the year, `DDD` is the three-digit day of the year, and `HHMMSS` is the local start time. For example, `log_2026333_103831.jsonl` represents November 29, 2026, at 10:38:31 AM.

A log is created before reader detection, so an unsuccessful attempt can leave a partial recording. Raw logs can contain account and transaction data even when the Card Data tab masks the account number; redact that data before sharing a recording.

## Repository Structure

```text
DATA440_Automation/
├── app.py
├── pyproject.toml
├── uv.lock
├── README.md
├── assets/
│   └── card-terminal-interaction.svg
├── logs/
│   ├──  log_YYYYDDD_HHMMSS.jsonl
│
├── notebooks/
│   └── Smart_Card_Explorer.ipynb
└── src/
    ├── __init__.py
    ├── card_reader.py
    ├── log_reader.py
    └── tlv_decoder.py
```

| File | Responsibility |
|---|---|
| `app.py` | Defines the Dash layout, tables, decoded displays, and callbacks for exploring saved recordings. |
| `src/card_reader.py` | Connects to the reader, selects a payment application, exchanges APDUs, and records the interaction. |
| `src/log_reader.py` | Lists and reads logs, pairs commands with responses, builds workflow steps, and extracts application labels. |
| `src/tlv_decoder.py` | Provides TLV and DOL helpers, example terminal values, and card-data decoding functions. |
| `assets/workflow.css` | Styles the Dash interface. |
| `notebooks/Smart_Card_Explorer.ipynb` | Supports independent development and testing of card communication. |
| `pyproject.toml` / `uv.lock` | Define and resolve the project's Python dependencies. |

## Current Limitations and Troubleshooting

- **`ModuleNotFoundError: No module named 'src'`:** Run `uv run python -m src.card_reader` from the repository root.
- **No readers detected:** Check the connection, driver, and PC/SC availability. The recorder requires hardware; Explorer can still display existing logs.
- **No card detected:** Confirm the selected reader is the intended contactless interface and present the card again. The current timeout handler has an incorrect logging call and may raise a `TypeError` after the five-minute wait.
- **New log missing from the dropdown:** Refresh the browser after recording finishes. Both programs must be launched from the same repository root.
- **No application label or Card Data:** The required tag may be absent, or an exchange may have failed. Inspect the Communication and Logs tabs for the recorded bytes and status words.
- **Incomplete record coverage:** The recorder currently reads only the final AFL entry's record range. The log reader also labels READ RECORD exchanges as `Other command`, so the Card Data display's READ RECORD filter does not yet recognize them. Card Data can still use tag `57` from a recorded GPO response.
- **Interrupted or unsuccessful interactions:** Some failure paths do not stop cleanly or write a interaction-end event. A partial log should not be interpreted as a completed interaction.

The application is under active development; available decoded information depends on both the card's responses and the current decoder coverage.
