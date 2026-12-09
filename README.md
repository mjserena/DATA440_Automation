# Smart-Card Explorer

**DATA 440: Automation & Workflows — Final Project**  
William & Mary · Fall 2026 · Mark J. Serena

Smart-Card Explorer is a Python application for recording, interpreting and visualizing the communication between a simulated merchant terminal and a contactless smart card or payment device.

The project makes the normally invisible dialogue between two computing devices observable: the commands issued by a terminal, the responses returned by a card, and the structured information that governs payment processing. Physical credit and debit cards and mobile payment devices, such as an iPhone using Apple Pay, provide different opportunities to explore this interaction.

## Table of contents

- [Project motivation](#project-motivation)
- [Quick start](#quick-start)
- [Exploring a recording](#exploring-a-recording)
- [EMV technical background](#emv-technical-background)
- [Communication workflow](#communication-workflow)
- [Application architecture](#application-architecture)
- [Interaction logs](#interaction-logs)
- [Data privacy and public distribution](#data-privacy-and-public-distribution)
- [Repository structure](#repository-structure)
- [Limitations and troubleshooting](#limitations-and-troubleshooting)
- [Future enhancements](#future-enhancements)
- [References](#references)

## Project motivation

To a consumer, a contactless payment appears remarkably simple: present a card or phone to a terminal and wait for an indication that the transaction has completed. Behind that interaction is a sophisticated exchange of structured data, governed by international standards, payment network specifications and issuer-specific application rules.

There is considerably more to a payment card than its account number and expiration date. Its embedded chip is a small computing device capable of storing application data, maintaining transaction counters, enforcing security requirements and performing cryptographic operations.

The motivation for this project is to investigate how these capabilities are exposed through the communication interface and how the information exchanged between a terminal and a card can influence transaction processing.

From an automation and workflows perspective, the project implements an end-to-end pipeline:

1. **Data acquisition:** Communicate with a smart card through a connected reader.
2. **Data persistence:** Record timestamped commands, responses and session events in a structured JSON Lines file.
3. **Data processing:** Reconstruct exchanges and interpret selected EMV data elements.
4. **Data visualization:** Dynamically generate a sequence diagram and detailed technical displays from the recorded interaction.

Recording and analysis are intentionally separate. Once an interaction has been recorded, it can be examined repeatedly without requiring a card or reader to be connected.

> **Scope:** This is an educational and investigative application, not a certified payment terminal. It supplies example terminal values, explores selected stages of EMV communication, and does not submit transactions to a bank or payment processor. Successful card communication does not establish that a financial transaction has been authorized or completed.

## Quick start

### Requirements and environment

The repository uses [`uv`](https://docs.astral.sh/uv/) for Python package and environment management. Consult `pyproject.toml` for the authoritative Python version requirement and dependency declarations; `uv.lock` records resolved dependencies.

Run the commands below from the repository root (the directory containing `main.py` and `pyproject.toml`).

```bash
uv sync
```

Principal application dependencies:

| Package | Purpose |
|---|---|
| `pyscard` | Smart-card communication through the operating system's PC/SC interface |
| `ber-tlv` | Parsing BER Tag-Length-Value encoded data |
| `dash` | Browser-based application interface and callbacks |
| `plotly` | Dynamic sequence diagrams using graphical shapes and annotations |

A compatible contactless smart-card reader and its required driver are needed to create a recording. **No reader is required to explore existing recordings.**

### Open Smart-Card Explorer

```bash
uv run python main.py
```

Open [http://127.0.0.1:8050](http://127.0.0.1:8050) in a browser, or use the address displayed in the terminal. Select an available recording in the **Logs** tab. The most recent recording is selected by default when logs are available.

Press **Ctrl+C** in the server terminal to stop the application.

### Record a new interaction

1. Connect a compatible contactless reader and install its driver if required.
2. Start the recorder from the repository root:

   ```bash
   uv run python -m src.card_reader
   ```

3. Check the displayed readers and selected interface. The recorder selects the first reader (`reader_index = 0`); if multiple readers or interfaces are present, confirm that this is the intended contactless interface.
4. Present your own card or an authorized device to the reader. The recorder waits up to five minutes for card detection. Keep the device in place until the interaction finishes.
5. The recorder creates a new JSONL file in `logs/`. On normal completion it records a `Program ended` event.

Use the module invocation (`-m src.card_reader`) so that Python resolves the project imports correctly. If Explorer is already running, create the recording in a second terminal and refresh the browser afterward to update the log list.

### Notebook development

```bash
uv run jupyter lab
```

The notebooks support interactive investigation of card communication and incremental development of the Plotly visualization. Relative log paths are resolved from the current working directory, so notebook kernels should use the repository root when calling the shared log-reading functions.

## Exploring a recording

The Dash interface provides five complementary views of a recorded interaction.

| Tab | Purpose |
|---|---|
| **Logs** | Select a recording and inspect its individual timestamped JSONL records, commands, responses and status words. |
| **Sequence Diagram** | Understand the overall chronological interaction through a dynamically constructed Plotly diagram. |
| **Communication** | Examine individual workflow steps, hexadecimal APDUs, status words and decoded SELECT PPSE, SELECT AID, GPO and READ RECORD information. |
| **Card Data** | View selected information extracted from Track 2 Equivalent Data (tag `57`), when available, including a masked account number, expiration and service code. |
| **Reader** | Examine reader identification, card detection, ATR and recording session timestamps. |

### Sequence diagram

The sequence diagram is designed to make the communication accessible to someone who is unfamiliar with hexadecimal APDUs or the EMV specifications.

Rather than displaying a static illustration of a theoretical EMV transaction, it represents the exchanges actually recorded in the selected JSONL log. The selected recording's filename, application label and optional description identify the diagram being viewed.

```mermaid
sequenceDiagram
    participant R as Card Reader / Simulated Terminal
    participant C as Payment Card
    Note over R,C: Card detected / ATR reported
    R->>C: 1. SELECT PPSE
    C-->>R: 90 00 - Success
    R->>C: 2. SELECT AID
    C-->>R: 90 00 - Success
    R->>C: 3. GET PROCESSING OPTIONS
    C-->>R: 90 00 - Success
    opt Application File Locator identifies records
        R->>C: 4. READ RECORD - SFI 1, Record 1
        C-->>R: 90 00 - Success
    end
```

*Illustrative sequence only. The application generates its own Plotly diagram from each recording; commands, record references and status words vary with the device.*

The Plotly implementation uses:

- Vertical participant lifelines to establish the two sides of the interaction.
- Blue command arrows directed toward the card.
- Green response arrows for `90 00` and red arrows for other status words (the initial color scheme is not a complete classification of warnings, continuation statuses and errors).
- Purple annotations for card detection and ATR information, when an ATR is recorded.
- Sequential exchange numbering and SFI/record identifiers for READ RECORD commands.
- Dynamically calculated figure height and lifeline dimensions based on the number of exchanges.

Time progresses from top to bottom. Vertical distances represent display spacing, **not measured elapsed time**. The ATR is activation information reported through the reader interface, not an APDU response.

The **Sequence Diagram** answers *what happened?* The **Communication** tab provides the complementary low-level view of *how it happened*, including raw bytes and interpretations of selected fields.

## EMV technical background

### What is EMV?

EMV takes its name from Europay, Mastercard and Visa, the organizations associated with its original development. Today, EMVCo maintains specifications for interoperable payment technologies, including contact and contactless chip payments.

A contact chip card communicates through physical electrical contacts. A contactless card or compatible mobile device communicates over a short-range radio interface. Although both can implement EMV payment applications, their processing rules and the available data can differ. This project focuses on contactless interactions and operates at the APDU interface exposed by the reader rather than capturing the underlying radio traffic. See [EMVCo Contact Chip](https://www.emvco.com/emv-technologies/emv-contact-chip/) and [EMVCo Contactless Chip](https://www.emvco.com/emv-technologies/emv-contactless-chip/).

EMV is not one small protocol document. Its specifications describe multiple layers, application data objects, processing rules, security mechanisms and contactless kernels. Book 3, *Application Specification*, is an important reference for application commands and data objects, while the contactless specifications provide additional processing rules and kernel-specific behavior. Across these specifications and proprietary extensions, the data-element vocabulary extends into the hundreds. Many individual elements contain several fields or bit flags with independent meanings.

### Physical cards and mobile wallets

A mobile wallet may present a payment token in place of the account number printed on a physical card. The token is not necessarily the same number as the underlying funding account, and its last four digits may differ. Device-based verification and application behavior may also differ from those of a physical card.

These differences make physical cards and mobile wallets interesting comparative subjects. An application label or ATR alone is not sufficient to establish the device type. See [EMVCo Payment Tokenisation](https://www.emvco.com/emv-technologies/payment-tokenisation/).

### PC/SC and APDUs

PC/SC provides a standard software interface for communicating with smart-card readers. The `pyscard` library gives Python access to this interface.

An Application Protocol Data Unit (APDU) is a structured command or response exchanged with a card. In a typical short command APDU, the following fields may appear:

| Field | Meaning |
|---|---|
| CLA | Command class |
| INS | Instruction code |
| P1, P2 | Instruction-specific parameters |
| Lc | Length of command data, when present |
| Data | Command data, when present |
| Le | Expected maximum response data length, when present |

A response contains optional data followed by two status bytes (`SW1`, `SW2`). In `pyscard`, the recorder receives them separately:

```python
resp, sw1, sw2 = cardservice.connection.transmit(apdu)
```

`resp` is a list of integers representing the response bytes; the status bytes are separate integers. The recorder converts these values into human-readable hexadecimal for the JSONL log. Spaces between hexadecimal bytes are formatting, not part of the transmitted data.

Selected status words and families encountered in smart-card communication:

| Status | Meaning |
|---|---|
| `90 00` | Command completed successfully |
| `61 xx` | Additional response data available |
| `62 xx`, `63 xx` | Warning conditions; meaning depends on the exact status |
| `6A 82` | File or application not found |
| `6A 83` | Record not found |
| `6C xx` | Incorrect expected response length; corrected length indicated |

A successful APDU status refers to that command, not payment authorization. The recorder includes handling for a corrected expected length and additional response data; the analyzer presents the exchanges recorded in the log.

### BER-TLV encoding

Many EMV response data objects use Basic Encoding Rules Tag-Length-Value (BER-TLV) encoding. Each object consists of:

| Component | Purpose |
|---|---|
| Tag | Identifies the data object; may occupy more than one byte |
| Length | Specifies the number of bytes in the value |
| Value | Contains the data or, for constructed objects, nested TLV objects |

For example, the following synthetic response data contains an AIP inside a constructed response template:

```text
77 04 82 02 20 00
```

```text
77  Response Message Template Format 2
└── 82  Application Interchange Profile
    ├── Length: 2 bytes
    └── Value: 20 00
```

A parser must respect tags and lengths and descend into constructed objects. Searching an arbitrary hexadecimal string for a tag value is not equivalent to parsing its structure.

A Data Object List (DOL) is different: it specifies a sequence of requested tags and lengths, without supplying the corresponding values. The PDOL, for example, tells the terminal which data to provide during GET PROCESSING OPTIONS.

### Selected EMV data elements

The following reference covers data objects relevant to the current project. It is not an exhaustive EMV dictionary, and inclusion does not imply that every bit or field is decoded by Explorer.

| Tag | Data element | Purpose |
|---|---|---|
| `4F` | Application Identifier (AID) | Identifies a payment application in an application directory entry |
| `50` | Application Label | Human-readable application name |
| `57` | Track 2 Equivalent Data | Account and associated payment application data |
| `5A` | Application PAN | Payment application account number |
| `5F20` | Cardholder Name | Name field associated with the application, when supplied |
| `5F24` | Application Expiration Date | Application expiration date |
| `5F28` | Issuer Country Code | Country associated with the issuer |
| `5F2A` | Transaction Currency Code | Currency supplied for the transaction |
| `5F34` | PAN Sequence Number | Distinguishes cards associated with the same PAN |
| `82` | Application Interchange Profile (AIP) | Application processing capabilities |
| `83` | Command Template | Carries PDOL-related data in a GPO command |
| `84` | Dedicated File Name | Identifies the selected application or directory |
| `87` | Application Priority Indicator | Indicates application selection priority |
| `8C`, `8D` | CDOL1, CDOL2 | Specify data requested for application cryptogram commands |
| `8E` | Cardholder Verification Method List | Cardholder verification rules |
| `94` | Application File Locator (AFL) | Identifies application records for retrieval |
| `95` | Terminal Verification Results (TVR) | Terminal verification result flags |
| `9A` | Transaction Date | Date supplied by the terminal |
| `9C` | Transaction Type | Type of transaction supplied by the terminal |
| `9F02` | Amount, Authorised | Transaction amount supplied by the terminal |
| `9F07` | Application Usage Control (AUC) | Restrictions on application use |
| `9F10` | Issuer Application Data (IAD) | Issuer-specific processing information |
| `9F1A` | Terminal Country Code | Terminal country |
| `9F26` | Application Cryptogram | Card-generated cryptographic value |
| `9F27` | Cryptogram Information Data (CID) | Indicates the cryptogram type |
| `9F36` | Application Transaction Counter (ATC) | Card application transaction counter |
| `9F37` | Unpredictable Number | Terminal-generated value used during processing |
| `9F38` | Processing Options Data Object List (PDOL) | Requested terminal data and lengths |
| `9F42` | Application Currency Code | Currency associated with the application |
| `9F66` | Terminal Transaction Qualifiers (TTQ) | Visa terminal capabilities and requirements in the applicable kernel |
| `9F6C` | Card Transaction Qualifiers (CTQ) | Visa card processing and verification requirements in the applicable kernel |
| `9F6E` | Form Factor Indicator (Visa) | Form-factor information in the applicable Visa context |

Some tags have payment-network-specific interpretations. The correct specification and application context matter when interpreting their values. Explorer decodes selected terminal values, Visa TTQ and CTQ flags, CID, AFL entries and selected READ RECORD fields; other objects may be identified without full semantic decoding.

## Communication workflow

The recorder explores the following stages. The actual sequence depends on the device, selected application and response status words.

| Stage | Purpose |
|---|---|
| Card detection and ATR | Establish a connection and record the Answer to Reset (ATR) reported by the reader. For contactless cards, this may be a reader-generated representation. |
| SELECT PPSE | Discover available contactless payment applications through the Proximity Payment System Environment (`2PAY.SYS.DDF01`). |
| SELECT AID | Select a payment application using its identifier and obtain application information, including a PDOL when supplied. |
| GET PROCESSING OPTIONS (GPO) | Supply example terminal values requested by the application and obtain processing information. |
| READ RECORD | Retrieve application records identified by the AFL, when provided. |

### Application selection

The recorder examines advertised applications and selects one using its application priority. This is a simplified selection policy rather than a complete implementation of EMV contactless application selection.

### Processing options and application records

During GPO, the recorder supplies illustrative terminal values in the order and lengths requested by the PDOL. These are inputs chosen by the program; they are not assertions that a merchant transaction or verification procedure has actually taken place.

The response may use template `80` or constructed template `77`. Depending on the application, it can include an AIP, AFL and other processing information. The AFL identifies application files and the record ranges to retrieve, including the number of records designated for offline data authentication. READ RECORD requests are issued for the identified records, and Explorer shows their individual Short File Identifier (SFI) and record number in the sequence diagram.

### Non-payment smart cards

Contactless communication does not imply that a device implements EMV. An electronic passport, for example, can be recognized by a compatible reader but does not normally expose the EMV payment application directory. The project includes exploratory application selection for an electronic passport after an unsuccessful PPSE selection; it does not implement passport authentication or personal-data retrieval.

## Application architecture

The design separates hardware communication, persistence, log processing, interpretation, visualization and presentation.

```mermaid
flowchart TD
    A[Contactless card or device] <-->|Reader and PC/SC| B[card_reader.py]
    B -->|Recorded events and APDUs| C[(JSONL logs)]
    C --> D[log_reader.py]
    D --> E[app.py - Dash interface]
    D --> F[sequence_diagram.py - Plotly]
    G[decoder.py - EMV utilities] --- B
    G --- E
    G --- F
    F -->|Plotly figure| E
    H[main.py] --> E
```

`card_reader.py` acquires the data independently of the viewer. `log_reader.py` reads recordings, associates commands with responses and reconstructs the workflow. `decoder.py` contains shared parsing and interpretation utilities. `sequence_diagram.py` builds the graphical representation and returns a Plotly figure, allowing it to be used independently of Dash.

For example, from the repository root in a Python or notebook environment:

```python
from src.log_reader import list_logs
from src.sequence_diagram import build_sequence_diagram

logs = list_logs()
if logs:
    fig = build_sequence_diagram(logs[-1])
    fig.show()
```

Within Dash, the selected filename is passed to `build_sequence_diagram()`, and the resulting figure is displayed with `dcc.Graph`. The graphical construction is isolated from the existing communication and card-data presentation logic.

## Interaction logs

### Format and naming

JSON Lines (`.jsonl`) stores one JSON object per line. This makes it possible to append records as an interaction progresses and analyze the recording later without access to the original hardware.

The recorder names files using:

```text
logs/log_YYYYDDD_HHMMSS.jsonl
```

`YYYY` is the year, `DDD` is the day of the year, and `HHMMSS` is local start time in 24-hour format. For example, `log_2026333_103831.jsonl` represents November 29, 2026, at 10:38:31 AM.

The `ts` field includes fractional seconds. A log is created before reader detection, so unsuccessful or interrupted attempts may leave partial recordings.

| Record type | Purpose |
|---|---|
| `event` | Session start, reader information, card detection, ATR or session end |
| `command` | Hexadecimal APDU sent to the card (`transmit`) |
| `response` | Hexadecimal response data (`received`) and separate `sw1`/`sw2` status fields |
| `error` | Recorded error information |
| `metadata` | Optional user-defined description of the recording |

The following example uses synthetic, non-account data:

```jsonl
{"ts":"2026333_103831.000001","type":"event","message":"Program started"}
{"ts":"2026333_103831.000002","type":"command","transmit":"00 A4 04 00 0E 32 50 41 59 2E 53 59 53 2E 44 44 46 30 31 00"}
{"ts":"2026333_103831.000003","type":"response","received":"","sw1":"0x6a","sw2":"0x82"}
```

This illustrates record structure only, not a complete session.

### Application labels and optional descriptions

The log selector always displays the filename. When a successful SELECT AID response supplies an Application Label (tag `50`), Explorer appends it to the displayed filename.

An optional description can be added manually by inserting a metadata record on its own line at the beginning of the JSONL file without replacing any existing record:

```json
{"type": "metadata", "description": "Physical Card"}
```

Metadata describes the recording as a whole and does not require a timestamp. Illustrative dropdown entries:

```text
log_2026339_193507.jsonl — VISA CREDIT — Physical Card
log_2026339_193959.jsonl — VISA DEBIT — iPhone Apple Wallet
log_2026339_201924.jsonl — US Passport
```

Application labels and descriptions are optional and are appended independently. They do not change the filename. Refresh the browser after editing a log. Descriptions are particularly useful when comparing physical cards with mobile wallets because the application label alone does not establish the device type.

## Data privacy and public distribution

Use only cards and devices you own or are authorized to examine.

The project implements basic Primary Account Number (PAN) masking at two distinct points:

- **Before logging:** The recorder invokes the PAN masking logic on a copy of the response so that the original in-memory response remains available for processing. For the implemented 16-digit Tag `57` case, the first 12 digits are replaced by zeros, retaining valid hexadecimal encoding and the response length.
- **At presentation:** The Card Data tab displays only the last four PAN digits, using asterisks for the preceding digits.

For illustration, a synthetic masked PAN in a log can appear as `0000000000001234`, while Card Data displays `************1234`.

**This is limited PAN masking, not comprehensive payment-data sanitization.** The current implementation does not establish coverage of every PAN length, every occurrence, other account-bearing tags (including `5A`, `56` and `9F6B`), or fragmented responses. Track data, cryptographic values, personal information and other sensitive fields may remain. Console output and notebook outputs may also contain unmasked values. Do not regard a log as safe for public distribution solely because its PAN appears masked.

Before publishing the repository:

- Use synthetic recordings or independently reviewed, comprehensively sanitized sample logs.
- Keep raw generated logs out of version control; use appropriate `.gitignore` rules.
- Review notebook outputs, console captures, screenshots and documentation for sensitive values.
- If raw recordings were previously committed, remove sensitive material from Git history as well as the current working tree. Deleting a file in a subsequent commit does not remove earlier versions.

## Repository structure

Key files and directories (generated logs and supplementary coursework files may vary):

```text
DATA440_Automation/
├── main.py
├── pyproject.toml
├── uv.lock
├── README.md
├── assets/
│   ├── card-terminal-interaction.svg
│   └── workflow.css
├── logs/
├── notebooks/
│   ├── Smart_Card_Explorer.ipynb
│   └── sequence_diagram.ipynb
└── src/
    ├── __init__.py
    ├── app.py
    ├── card_reader.py
    ├── decoder.py
    ├── log_reader.py
    └── sequence_diagram.py
```

| File | Responsibility |
|---|---|
| `main.py` | Application entry point |
| `src/app.py` | Dash layout, tab content, callbacks and presentation |
| `src/card_reader.py` | Reader connection, APDU exchanges and JSONL recording |
| `src/decoder.py` | Shared TLV, APDU, DOL and EMV decoding utilities; PAN masking logic |
| `src/log_reader.py` | Log discovery, reading, exchange reconstruction, metadata and workflow construction |
| `src/sequence_diagram.py` | Dynamic Plotly figure construction |
| `assets/` | CSS and static interaction illustration |
| `notebooks/` | Interactive development and experimentation |
| `pyproject.toml`, `uv.lock` | Python environment and dependencies |

## Limitations and troubleshooting

- **Import errors (`No module named 'src'`):** Use the documented module invocation and run from the repository root.
- **No readers detected:** Check hardware, drivers and PC/SC availability.
- **No card detected:** Confirm that the selected reader interface supports contactless communication and present the device again.
- **No logs or missing descriptions:** Confirm that both recorder and viewer use the same repository root and refresh the browser.
- **Missing images or styles:** Confirm that `assets/` is in the repository root.
- **No application label or Card Data:** The necessary data objects may be absent or the relevant exchange may have failed. Examine Communication and Logs.
- **SELECT PPSE unsuccessful:** The device may not expose an EMV contactless payment application.
- **Partial recordings:** Interrupted sessions may lack a session-end event or a response to the last command. Sequence diagrams pair recorded commands with responses and may omit unmatched commands; consult the raw Logs tab for the complete available record.
- **Decoder coverage:** The application interprets selected EMV objects rather than every standardized or proprietary tag. A recorded value does not imply complete decoding, validation or cryptographic verification.
- **Payment processing:** No issuer authorization, clearing, settlement or full EMV kernel implementation is provided. The diagram is an interaction trace, not proof of payment completion.

## Future enhancements

The current project provides a working acquisition, recording, interpretation and visualization pipeline. Potential research and development extensions include:

- Side-by-side comparison of physical cards and mobile wallet recordings.
- A consolidated inventory of the data elements returned during an interaction.
- More extensive interpretation of AIP, AUC, CVM lists and network-specific data objects.
- More comprehensive status-word descriptions and classification.
- Links between sequence diagram exchanges and the detailed Communication view.
- Automated tests with synthetic recordings, including malformed and interrupted exchanges.
- Expanded privacy safeguards and regression tests for log sanitization.
- Further exploration of non-payment smart cards as a separate research direction.

## References

### Standards and payment technology

- EMVCo, [EMV Contact Chip](https://www.emvco.com/emv-technologies/emv-contact-chip/).
- EMVCo, [EMV Contactless Chip](https://www.emvco.com/emv-technologies/emv-contactless-chip/).
- EMVCo, [Specifications and Associated Bulletins](https://www.emvco.com/specifications/). Relevant documents include *EMV Integrated Circuit Card Specifications for Payment Systems, Book 3 — Application Specification* (v4.4) and the applicable *EMV Contactless Specifications for Payment Systems*, including Entry Point and kernel specifications.
- EMVCo, [EMV Payment Tokenisation](https://www.emvco.com/emv-technologies/payment-tokenisation/).
- ISO/IEC 7816-4, *Identification cards — Integrated circuit cards — Part 4: Organization, security and commands for interchange*.
- ISO/IEC 14443 series, *Cards and security devices for personal identification — Contactless proximity objects*.

### Software documentation

- [pyscard User's Guide](https://pyscard.sourceforge.io/user-guide.html)
- [Dash Documentation](https://dash.plotly.com/)
- [Plotly Python Documentation](https://plotly.com/python/)
- [Plotly Shapes](https://plotly.com/python/shapes/) and [Text and Annotations](https://plotly.com/python/text-and-annotations/)
- [JSON Lines](https://jsonlines.org/)
- [uv Documentation](https://docs.astral.sh/uv/)

---

Developed as the final project for DATA 440: Automation & Workflows at William & Mary. The project is intended to support technical education, investigation and experimentation with authorized smart-card interactions.
