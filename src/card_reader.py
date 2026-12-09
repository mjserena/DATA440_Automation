#!/usr/bin/env python
# coding: utf-8
"""
EMV Contactless Card Reader.

This program communicates with contactless smart cards using
the PC/SC interface and the Python pyscard library.

The program initiates communication with the card, retrieves
the Answer to Reset (ATR), selects the payment application,
and exchanges Application Protocol Data Unit (APDU) commands
and responses.

The APDU exchanges are recorded in a JSON log file for
subsequent analysis and visualization by the companion
EMV Contactless Transaction Analyzer (app.py).

Developed as part of DATA 440 - Automation and Workflow
at William & Mary.

Project Motivation
------------------
This project grew out of an interest in understanding how
the embedded chips in payment cards communicate with merchant
terminals and other card-reading devices.

What appears to the consumer to be a relatively simple
transaction, tapping a card against a payment terminal,
actually involves a sophisticated exchange of information
governed by international standards and payment network
specifications.

There is considerably more to a payment card than its card
number and expiration date. The embedded chip is effectively
a small computing device capable of storing and processing
data, maintaining transaction counters, enforcing security
requirements, and performing cryptographic operations.

The interaction between the card and the terminal involves
application discovery and selection, an exchange of terminal
and card capabilities, cardholder verification requirements,
transaction processing, risk management, and the generation
of cryptographic data.

Of particular interest is how the information exchanged
between the card and the terminal can influence the manner
in which a transaction is processed.

The objective of this project is to make these otherwise
largely invisible interactions observable and understandable
by capturing, decoding, and examining the underlying
communications.

The complexity of this environment is reflected in the EMV
specifications themselves. Book 3, Application Specification,
Version 4.4, alone documents nearly 150 data object entries.
When the contactless specifications, payment network-specific
extensions, and issuer-specific data elements are considered,
the number extends into the hundreds.

Many of these data elements are themselves composed of
multiple fields or individual bit settings, each carrying
a specific meaning and potentially influencing the manner
in which a transaction is processed.

What appears to the consumer to be a simple tap of a card
against a merchant terminal is, in reality, a sophisticated
exchange of structured data between two computing devices.

The project is intended as an educational and investigative
tool rather than an implementation of a fully functional
payment terminal.

Usage
-----
From the repository root, start the recorder:

    uv run python -m src.card_reader
"""
__author__ = "Mark J Serena"

from src.decoder import (
    DOL_NAMES,
    find_tag,
    find_all,
    print_tlv,
    parse_dol,
    terminal_values,
    show_ttq_values,
    build_dol_data,
    explain_gpo,
    parse_track2,
    decode_afl,
    sanitize_pan,
)

from smartcard.System import readers
from smartcard.CardRequest import CardRequest
from smartcard.Exceptions import CardRequestTimeoutException
from smartcard.util import toHexString
from smartcard.scard import SCARD_LEAVE_CARD

from ber_tlv.tlv import Tlv

import sys
from pathlib import Path
from datetime import datetime as dt
import json

# Find a contactless card reader and connect to a payment card
# This list readers, then identify contactless candidates by the substring
# `PICC` in their names. This is a name-based filter.
# The card request waits up to 300 seconds on **any reader in that filtered list**,
# although the printed wait message names only its first entry.
# Place the card on the reader. Once detected, the notebook connects and prints the ATR
# reported by PC/SC.
# If no readers exist or the wait times out, the cell raises `SystemExit`.
# If no PICC reader matches, it only prints a message; do not continue until a
# connection has been established.


def write_log(record_type, data):
    """Write a JSONL record"""
    record = {
        "ts": dt.now().strftime("%Y%j_%H%M%S.%f"),
        "type": record_type,
        **data
    }

    json.dump(record, f)
    f.write("\n")
    f.flush()


# Date
now = dt.now().strftime("%Y%j_%H%M%S")

# Ensure the logs directory exists
Path("logs").mkdir(exist_ok=True)

# Create the log file in the logs directory
log_file_name = "log_" + now + ".jsonl"
log_file_path = Path("logs") / log_file_name

f = open(log_file_path, "w", encoding="utf-8")
write_log("event", {"message": "Program started"})

print()
print("Smart Card Explorer — Starting a merchant terminal <-> card interaction")
print()
reader_list = readers()

if not reader_list:
    message = "No smart card readers detected"
    write_log("error", {"message": "No smart card readers detected"})
    raise RuntimeError(message)

print("Connected readers:")
for i, reader in enumerate(reader_list):
    print(f"  {i}: {reader}")
    # Reader discovered
    write_log("event", {"reader": str(reader)})

# Select the reader
reader_index = 0
selected_reader = reader_list[reader_index]
print()
print("Selected reader:", selected_reader)

write_log("event", {
    "message": "Reader selected",
    "reader": str(selected_reader),
})
print()
print("Place your card or payment device on the reader.")
print("Keep it in place until session finishes.")
print("Waiting up to 5 minutes for a card...")
print()
try:
    cardservice = CardRequest(
        timeout=300,
        readers=[selected_reader]
    ).waitforcard()

except CardRequestTimeoutException:
    message = "No card detected within 5 minutes"
    write_log("error", {"message": message})
    raise RuntimeError(message)

print("Card detected. Reading application information...")
# Card detected
write_log("event", {"message": "Card detected"})

cardservice.connection.connect(disposition=SCARD_LEAVE_CARD)
card_ATR = toHexString(cardservice.connection.getATR())

print(f"Card_ATR: {card_ATR}")
# ATR received
write_log("event", {"card_ATR": card_ATR})



# Select the contactless payment directory
# An **Application Protocol Data Unit (APDU)** is a command or response message
# used in card communication.
# Here the notebook sends SELECT for `2PAY.SYS.DDF01`,
# the Proximity Payment System Environment (PPSE), to discover advertised payment 
# applications.
# The code prints the outgoing command, response data, and status bytes.
# `90 00` is the expected success status.
# The response data is stored in `ppse_response`,
# separately from `status_byte_1` and `status_byte_2`.
# The table below explains this SELECT command.

# Byte(s)   Name  Meaning
# -------------
# `00`      CLA - Class: standard ISO 7816 command
# `A4`      INS - Instruction: SELECT
# `04`      P1 -  Select by DF name (i.e. by AID/name, not file ID)
# `00`      P2 -  Return the FCI, first or only occurrence
# `0E`      Lc -  Length of the data field that follows (14 bytes)
# `32 50 41 59 2E 53 59 53 2E 44 44 46 30 31` - Data - ASCII for `2PAY.SYS.DDF01`
# `00`      Le - Expect up to 256 bytes in the response


def transmit(apdu):
    """Transmit an APDU, following 6C (wrong Le) and 61 (more data) status words."""

    # Send initial command
    # APDU command
    write_log("command", {"transmit": toHexString(apdu)})
    resp, status_byte_1, status_byte_2 = cardservice.connection.transmit(apdu)

    # Response received
    # See if it contains a PAN
    # If it does mask it as needed
    resp = sanitize_pan(resp)
    # APDU response
    write_log("response", {
        "received": toHexString(sanitize_pan(resp)),
        "sw1": hex(status_byte_1),
        "sw2": hex(status_byte_2)
    })

    if status_byte_1 == 0x6C:  # Resend with the correct Le
        apdu_retry = apdu[:-1] + [status_byte_2]
        write_log("command", {"transmit": toHexString(apdu_retry)})
        resp, status_byte_1, status_byte_2 = cardservice.connection.transmit(apdu_retry)
        write_log("response", {
            "received": toHexString(resp),
            "sw1": hex(status_byte_1),
            "sw2": hex(status_byte_2)
        })


    data = list(resp)

    while status_byte_1 == 0x61:  # Fetch remaining data
        get_response = [0x00, 0xC0, 0x00, 0x00, status_byte_2]
        write_log("command", {"transmit": toHexString(get_response)})

        resp, status_byte_1, status_byte_2 = cardservice.connection.transmit(get_response)
        write_log("response", {
            "received": toHexString(resp),
            "sw1": hex(status_byte_1),
            "sw2": hex(status_byte_2)
        })

        data += resp

    return data, status_byte_1, status_byte_2

def select_passport():
    """Attempt to select the ICAO electronic passport application."""

    passport_aid = list(bytes.fromhex("A0 00 00 02 47 10 01"))

    passport_select_apdu = [
        0x00,
        0xA4,
        0x04,
        0x0C,
        len(passport_aid)
    ] + passport_aid

    print("Attempting to select electronic passport application.")

    response, sw1, sw2 = transmit(passport_select_apdu)

    print("Response:", toHexString(response))
    print(f"Status: {sw1:02X} {sw2:02X}")

    return response, sw1, sw2

# APDU stands for Application Protocol Data Unit.
# It’s the standard message format for talking to a smart card.
# one APDU is one message, and the card’s reply is another.

# Smart cards work on a strict question-and-answer basis. The card never sends anything
# on its own. The program sends a command APDU, the card does the work, and it sends 
# back a response APDU.

# Encode the directory name as the SELECT command data.
ppse = list(b"2PAY.SYS.DDF01")

# SELECT by name: header + data length + directory name + expected response length.
ppse_select_apdu = [0x00, 0xA4, 0x04, 0x00, len(ppse)] + ppse + [0x00]

print("Command_to_Card: ", toHexString(ppse_select_apdu))
print()
ppse_response, status_byte_1, status_byte_2 = transmit(ppse_select_apdu)

print("Response_from_Card: ", toHexString(ppse_response))
print()
print(f"Status: {status_byte_1:02X} {status_byte_2:02X}")

# Verify successful SELECT PPSE
if (status_byte_1, status_byte_2) != (0x90, 0x00):

    status = f"{status_byte_1:02X} {status_byte_2:02X}"

    print(f"Select PPSE failed: {status}")

    if (status_byte_1, status_byte_2) == (0x6A, 0x82):
        print("EMV payment application directory not found.")
        print("This may be a non-payment contactless smart card.")
        # Check to see if this is a US Passport
        select_passport()
        if (status_byte_1, status_byte_2) == (0x90, 0x00):
            print("Appears to be a US Passport")

    write_log("event", {
        "message": "Program ended",
        "reason": "SELECT PPSE unsuccessful",
        "status": status
    })

    cardservice.connection.disconnect()
    f.close()

    print("Interaction ended. You may remove your card.")
    print(f"Interaction saved to: {log_file_name}")

    sys.exit(1)

# **PPSE response structure** (contactless `2PAY.SYS.DDF01`).
# Tags marked optional may be absent depending on the card.
# ```text
# 6F  File Control Information (FCI) Template
# ├─ 84  DF Name ("2PAY.SYS.DDF01")
# └─ A5  FCI Proprietary Template
#     └─ BF0C  FCI Issuer Discretionary Data
#         ├─ 61  Application Template  (one per application)
#         │   ├─ 4F  AID
#         │   ├─ 50  Application Label
#         │   ├─ 87  Application Priority Indicator (optional)
#         │   └─ 9F2A  Kernel Identifier (optional)
#         └─ 61  Application Template  (second app, if any)
# ```

# Find the applications in the directory response
# Card responses use **Tag-Length-Value (TLV)** encoding.
# The parser represents constructed fields as nested lists of tag/value pairs similar
# to a Python dictionary. The next two helpers walk those lists:
# - `find_tag` returns the first matching value or `None`, while
# - `find_all` returns all matches.
# After a successful PPSE SELECT, the following cell finds application templates (`61`)
#  and prints each application’s AID (`4F`), label (`50`), and priority number
# (the low four bits of `87`). It assumes each application has an AID; missing labels
# and priorities are displayed as dashes.
# `status_byte_1` and `status_byte_2` together, the two bytes form the status word.
# If SELECT does not return `90 00`, the application list is cleared.
# The failure message does not establish the precise reason for the unsuccessful SELECT.


# Check the status bytes returned by the PPSE SELECT command.

if (status_byte_1, status_byte_2) == (0x90, 0x00):
    # Appears that the Select for the PPSE was successful
    ppse_tlv = Tlv.parse(bytes(ppse_response))
    # Find all the Application Templates
    # one entry per application
    apps = find_all(ppse_tlv, 0x61)

    # Are there any Application Templates?
    if not apps:
        print("PPSE returned no applications")
    else:
        print(f"{'#':<3} {'AID':<24} {'Label':<20} Priority")
        for n, app in enumerate(apps, 1):
            # Find Application Dedicated File (ADF) Name
            aid_bytes = find_tag(app, 0x4F)
            # Find Application Label
            label = find_tag(app, 0x50)
            # Find Application Priority Indicator
            prio = find_tag(app, 0x87)
            print(f"{n:<3} {aid_bytes.hex(' ').upper():<24} "
                  f"{label.decode('ascii', 'replace') if label else '-':<20} "
                  f"{prio[0] & 0x0F if prio else '-'}")

# If the status word is not 90 00, clear the application list.
if (status_byte_1, status_byte_2) != (0x90, 0x00):
    print(f"PPSE select failed: {status_byte_1:02X} {status_byte_2:02X}")
    apps = []


# Choose and select an application
# The program selects the application with the lowest priority number from 1–15.
# A missing or zero priority receives the ranking value `16`, so it sorts after
# explicitly ranked applications. Ties retain the first listed application. T
# his simplified policy uses only the low four bits of tag `87`.
# The next cells send SELECT using the chosen AID and store its data in
# `app_select_response`. The earlier `ppse_response` remains separate,
# while `status_byte_1` and `status_byte_2` are overwritten.
# If there are no applications, the code prints “Nothing to select.”
# Check for `90 00` and response data before continuing: the later parsing cell
# does not enforce that check.


def app_priority(app):
    """Lower number = higher priority. 0 or missing means 'no priority given'."""
    prio = find_tag(app, 0x87)
    n = (prio[0] & 0x0F) if prio else 0
    return n if n else 16


# Are there any Application Templates?

if not apps:
    print("Nothing to select")
else:
    chosen = min(apps, key=app_priority)     # ties keep the first listed
    # Find Application Dedicated File (ADF) Name
    aid = list(find_tag(chosen, 0x4F))
    print("Selecting AID:", toHexString(aid))

    app_select_apdu = [0x00, 0xA4, 0x04, 0x00, len(aid)] + aid + [0x00]
    app_select_response, status_byte_1, status_byte_2 = transmit(app_select_apdu)

    print("Response:", toHexString(app_select_response))
    print(f"Status: {status_byte_1:02X} {status_byte_2:02X}")


# Inspect the application’s SELECT response
# `Tlv.parse` converts `app_select_response` into nested tag/value items.
# print(app_select_tlv) displays the parsed Python structure. The recursive helper
# print_tlv displays an indented tree with hexadecimal leaf values.
# The program inspects data already in memory and send no card commands.


# Parse the data returned by the application SELECT (status bytes are separate).
app_select_tlv = Tlv.parse(bytes(app_select_response))

print("Parsed TLV structure")
print(app_select_tlv)


print("Indented TLV structure")
print_tlv(app_select_tlv)


# Locate the requested terminal data (PDOL)
# Tag `9F38` identifies the **Processing Options Data Object List (PDOL)**.
# It describes the terminal data the application requests for GPO: an ordered
# list of tags and required byte lengths, rather than the values themselves.
# The next display prints the raw PDOL in hexadecimal, or “No PDOL found”
# if the tag is absent. The following steps decode this list and use it to construct the requested data.


# Find Processing Options Data Object List (PDOL)
# 9F38 identifies the PDOL within the parsed application response.
pdol = find_tag(app_select_tlv, 0x9F38)

if pdol is None:
    print("No PDOL found")
else:
    print("Processing Options Data Object List (PDOL):\n", pdol.hex(" ").upper())


# ### Decode the PDOL entries
# `parse_dol` reads each tag (including multi-byte tags) and its one-byte requested length.
# It assumes well-formed input and does not check for truncated entries.
# The next display uses a partial name dictionary, so “Unknown” means that a
# descriptive name is unavailable in that dictionary. It prints the requested lengths
# and their sum. An absent or empty PDOL produces an empty list and a total of zero.


pdol = find_tag(app_select_tlv, 0x9F38)
pdol_items = parse_dol(pdol) if pdol else []

print(f"{'Tag':<6} {'Len':>3}  Name")
for tag, length in pdol_items:

    print(f"{tag:<6X} {length:>3}  {DOL_NAMES.get(tag, 'Unknown')}")

print("Total PDOL data length:", sum(length for _, length in pdol_items))


# Build terminal values and send GPO
# The next cell defines example values:
#   TTQ `34 00 00 00`,
#   USD 1.00 authorised amount,
#   zero other amount,
#   USA/USD codes,
#   an all-zero TVR,
#   the execution computer’s current date,
#   purchase transaction type,
#   and four random bytes.
# These values are supplied by the program/terminal;
# they are not read from the card or evidence that verification checks were performed.
# `build_dol_data` concatenates values in PDOL order,
# without individual tags or lengths.
# Unknown tags receive zeros.
# Short values are left-padded with zeros, and long values retain their rightmost bytes;
# this is generic byte adjustment rather than field-specific validation.
# The data is wrapped in template `83` and sent with GET PROCESSING OPTIONS (`80 A8`).
# With no requested values, the template is `83 00`.
# This construction assumes lengths that fit its one-byte encoding.
# The `transmit` helper retries the initial command once on `6C` (corrected expected response length),
# then follows `61` statuses with GET RESPONSE commands and joins their data.
# It does not separately handle `6C` during that loop. Earlier SELECT commands bypass this helper.
# There are three helper functions:
# - terminal_values
# - build_dol_data
# - transmit
# It then builds the PDOL data, sends the GPO command, and prints the command, response, and final status.


pdol_data = build_dol_data(pdol_items)
print("PDOL data:", pdol_data.hex(" ").upper())

# Command data is the Command Template: 83 <length> <PDOL data>
gpo_data = bytes([0x83, len(pdol_data)]) + pdol_data
gpo_apdu = [0x80, 0xA8, 0x00, 0x00, len(gpo_data)] + list(gpo_data) + [0x00]
print("Command: ", toHexString(gpo_apdu))

gpo_response, status_byte_1, status_byte_2 = transmit(gpo_apdu)
print("Response:", toHexString(gpo_response))
print(f"Status:   {status_byte_1:02X} {status_byte_2:02X}")


# Interpret the processing-options response
# If the GPO command receives a status `90 00`, the next step is to parse the GPO response.
# In template `80`, the first two value bytes hold the **Application Interchange Profile (AIP)**
# and the remainder holds the **Application File Locator (AFL)**.
# In template `77`, the code finds them under tags `82` and `94`.
# The AIP is displayed as hexadecimal. Each four-byte AFL entry gives a short file identifier (SFI),
# first and last record numbers, and a count of records used for offline data authentication.
# The code extracts the SFI by shifting the first byte right by three and prints these references;
# it assumes complete four-byte entries.


if (status_byte_1, status_byte_2) == (0x90, 0x00):
    gpo_tlv = Tlv.parse(bytes(gpo_response))
    print_tlv(gpo_tlv)
    explain_gpo(gpo_tlv)
else:
    sys.exit(
        f"GPO failed: {status_byte_1:02X} {status_byte_2:02X}"
    )

show_ttq_values(terminal_values())

template = gpo_tlv[0][0]

if template == 0x80:                           # Format 1
    raw = gpo_tlv[0][1]
    aip, afl = raw[:2], raw[2:]
elif template == 0x77:                         # Format 2
    aip = find_tag(gpo_tlv, 0x82)
    afl = find_tag(gpo_tlv, 0x94)
else:
    aip = afl = None
    print("Unexpected response template:", f"{template:X}")

if aip:
    print("\nAIP:", aip.hex(" ").upper())

if afl:
    print("AFL entries (records to read next):")

    for sfi, first, last, oda in decode_afl(afl):

        print(
            f"  SFI {sfi}, records {first}-{last}, "
            f"{oda} used for offline data auth"
        )

        # Read every record identified by this AFL entry.
        for record_number in range(first, last + 1):
            print()
            print(
                f"Issue READ RECORD to SFI {sfi}, "
                f"record {record_number}"
            )

            read_record_apdu = [
                0x00,
                0xB2,
                record_number,
                (sfi << 3) | 0x04,
                0x00,
            ]

            record_response, status_byte_1, status_byte_2 = transmit(
                read_record_apdu
            )

            print(
                f"Status: {status_byte_1:02X} "
                f"{status_byte_2:02X}"
            )

            if (status_byte_1, status_byte_2) == (0x90, 0x00):
                record_tlv = Tlv.parse(bytes(record_response))
                print_tlv(record_tlv)

                cvm_list = find_tag(record_tlv, 0x8E)
                if cvm_list is not None:
                    print("CVM List:", cvm_list.hex(" ").upper())
                else:
                    print("This record does not contain a CVM List.")
            else:
                print(
                    f"READ RECORD failed: "
                    f"{status_byte_1:02X} {status_byte_2:02X}"
                )
else:
    print("No AFL returned; no application records identified for reading.")


# Tag 57 - Track 2 Data
tag_57 = find_tag(gpo_tlv, 0x57)

if tag_57 != None:
    track2 = parse_track2(tag_57)
    print("Tag 57 - Track 2 Equivalent Data")
    print("(D)PAN:", track2["PAN"])
    print("Expiration:", track2["Expiration"])
    print("Service Code:", track2["Service Code"])

write_log("event", {"message": "Program ended"})
f.close()
print()
print("Interaction complete. You may remove your card.")

print(f"Interaction saved to: {log_file_name}")

print("To view this interaction from a log run this command:\n uv run python main.py")
print()
print("If Explorer is already open, refresh the page.")
print(f"Select {log_file_name} in the Logs tab.")


# Reference: response hierarchies
# These diagrams illustrate response structures, not physical card memory.
# The exact fields depend on the application; the code searches nested tags
# rather than assuming a fixed position.
# **Application SELECT response**
# ```text
# 6F  File Control Information (FCI) template
# ├── 84    Dedicated File name / selected application identifier
# └── A5    FCI proprietary template
#     ├── 50    Application label
#     ├── 9F38  Processing Options Data Object List (PDOL)
#     ├── 5F2D  Language preference
#     ├── 9F11  Issuer code table index
#     ├── 9F12  Application preferred name
#     └── BF0C  FCI issuer discretionary data
# ```
# **PPSE SELECT response**
# ```text
# 6F  File Control Information (FCI) template
# ├── 84    Directory name: 2PAY.SYS.DDF01
# └── A5    FCI proprietary template
#     └── BF0C  FCI issuer discretionary data
#         ├── 61  Application template
#         │   ├── 4F  Application identifier (AID)
#         │   ├── 50  Application label
#         │   └── 87  Application priority indicator (if present)
#         └── 61  Additional application template, if present
# ```
# The PPSE label inside each `61` template describes that application.
# Selecting its AID returns a separate application response.


