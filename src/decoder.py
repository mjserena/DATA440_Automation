#!/usr/bin/env python
# coding: utf-8

"""Shared APDU, TLV and EMV utilities for Smart-Card Explorer.

Provides data interpretation, example terminal values, and legacy
command-line presentation helpers without a dependency on Dash.
"""

import sys
import os
import datetime
import re
from pathlib import Path
from ber_tlv.tlv import Tlv


# --------------------------------------------------
# Constants
# --------------------------------------------------
# Names of terminal data objects currently recognized by the explorer.

DOL_NAMES = {
    0x9F66: "Terminal Transaction Qualifiers (TTQ)",
    0x9F02: "Amount, Authorised",
    0x9F03: "Amount, Other",
    0x9F1A: "Terminal Country Code",
    0x95:   "Terminal Verification Results (TVR)",
    0x5F2A: "Transaction Currency Code",
    0x9A:   "Transaction Date (YYMMDD)",
    0x9C:   "Transaction Type",
    0x9F37: "Unpredictable Number",
}

# Names and descriptions of application record data elements.

RECORD_TAGS = {
    0x56: (
        "Track 1 Data",
        "Account information in Track 1 format."
    ),
    0x57: (
        "Track 2 Equivalent Data",
        "Account and expiration information in Track 2 format."
    ),
    0x5A: (
        "Application Primary Account Number (PAN)",
        "Account number associated with the payment application."
    ),
    0x5F20: (
        "Cardholder Name",
        "Name associated with the payment application."
    ),
    0x5F24: (
        "Application Expiration Date",
        "Date after which the application expires."
    ),
    0x5F25: (
        "Application Effective Date",
        "Date from which the application is valid."
    ),
    0x5F28: (
        "Issuer Country Code",
        "Country associated with the card issuer."
    ),
    0x5F34: (
        "PAN Sequence Number",
        "Distinguishes cards having the same PAN."
    ),
    0x8C: (
        "Card Risk Management Data Object List 1 (CDOL1)",
        "Terminal data requested for the first GENERATE AC command."
    ),
    0x8D: (
        "Card Risk Management Data Object List 2 (CDOL2)",
        "Terminal data requested for the second GENERATE AC command."
    ),
    0x8E: (
        "Cardholder Verification Method (CVM) List",
        "Supported cardholder verification rules."
    ),
    0x8F: (
        "Certification Authority Public Key Index",
        "Identifies a certification authority public key."
    ),
    0x90: (
        "Issuer Public Key Certificate",
        "Issuer public key information."
    ),
    0x92: (
        "Issuer Public Key Remainder",
        "Additional issuer public key information."
    ),
    0x9F07: (
        "Application Usage Control",
        "Restrictions on the use of the payment application."
    ),
    0x9F08: (
        "Application Version Number",
        "Version of the payment application."
    ),
    0x9F0D: (
        "Issuer Action Code - Default",
        "Issuer-defined default transaction processing criteria."
    ),
    0x9F0E: (
        "Issuer Action Code - Denial",
        "Issuer-defined transaction denial criteria."
    ),
    0x9F0F: (
        "Issuer Action Code - Online",
        "Issuer-defined online processing criteria."
    ),
    0x9F32: (
        "Issuer Public Key Exponent",
        "Issuer public key information."
    ),
    0x9F42: (
        "Application Currency Code",
        "Currency associated with the payment application."
    ),
    0x9F46: (
        "ICC Public Key Certificate",
        "Chip public key information."
    ),
    0x9F47: (
        "ICC Public Key Exponent",
        "Chip public key information."
    ),
    0x9F48: (
        "ICC Public Key Remainder",
        "Additional chip public key information."
    ),
    0x9F49: (
        "Dynamic Data Authentication Data Object List (DDOL)",
        "Terminal data requested for dynamic data authentication."
    ),
    0x9F4A: (
        "Static Data Authentication Tag List",
        "Identifies additional data used in authentication."
    ),
}

# --------------------------------------------------
# General TLV utilities
# --------------------------------------------------
# Search parsed TLV structures, including nested constructed tags.

def find_tag(tlv_items, target_tag):
    """Return the first value for target_tag, searching nested lists, or None."""
    for tag, value in tlv_items:
        if tag == target_tag:
            return value
        if isinstance(value, list):
            result = find_tag(value, target_tag)
            if result is not None:
                return result
    return None


def find_all(tlv_items, target_tag):
    """Return every value for target_tag, searching nested lists."""
    found = []
    for tag, value in tlv_items:
        if tag == target_tag:
            found.append(value)
        if isinstance(value, list):
            found.extend(find_all(value, target_tag))
    return found


# --------------------------------------------------
# APDU and status word utilities
# --------------------------------------------------
# Interpret recorded command fields and response status words.

def successful_response(exchange):
    """Return whether a recorded APDU response has status 90 00."""
    return (
        int(exchange["sw1"], 16), int(exchange["sw2"], 16)
    ) == (0x90, 0x00)


def decode_command_fields(exchange):
    """Decode the short command format emitted by the card reader."""
    command = bytes.fromhex(exchange["transmit"])
    if len(command) < 5 or command[4] == 0:
        raise ValueError("This command uses an unsupported APDU format.")
    length = command[4]
    if len(command) not in (5 + length, 6 + length):
        raise ValueError("The command length does not match its Lc field.")
    data = command[5:5 + length]
    selecting = exchange["name"] == "SELECT AID"
    rows = [
        ("CLA", f"{command[0]:02X}", "Command class"),
        ("INS", f"{command[1]:02X}", exchange["name"]),
        ("P1", f"{command[2]:02X}",
         "Select by application name" if selecting else "Processing parameter"),
        ("P2", f"{command[3]:02X}",
         "Request file control information" if selecting else "Processing parameter"),
        ("Lc", f"{length:02X}", f"{length} bytes of command data"),
        ("Data", data.hex(" ").upper(),
         "Application identifier (AID)" if selecting else "PDOL command template"),
    ]
    if len(command) == 6 + length:
        rows.append((
            "Le", f"{command[-1]:02X}",
            f"Up to {command[-1] or 256} response data bytes",
        ))
    return data, rows


# --------------------------------------------------
# Data Object List (DOL) processing
# --------------------------------------------------
# Parse requested fields and construct example terminal data.

def parse_dol(data):
    """Parse a Data Object List into [(tag, length), ...].

    Raise ValueError if a tag or its length byte is truncated.
    An empty input returns an empty list.
    """
    items = []
    i = 0

    while i < len(data):
        tag = data[i]
        i += 1

        # On the first byte, five low bits set means another tag byte follows
        # Meaning its a multi-byte tag
        more_tag_bytes = (tag & 0x1F) == 0x1F
        while more_tag_bytes:
            if i == len(data):
                raise ValueError("DOL ends in the middle of a tag")

            tag_byte = data[i]
            i += 1
            # Append the next byte to the tag
            # Since its a multi-byte tag
            tag = (tag << 8) | tag_byte

            # On subsequent bytes, the high bit tells us whether to keep reading.
            more_tag_bytes = (tag_byte & 0x80) != 0

        if i == len(data):
            raise ValueError(f"DOL tag {tag:X} is missing its length byte")

        length = data[i]
        i += 1
        items.append((tag, length))

    return items


def terminal_values():
    """Values this 'terminal' supplies for each PDOL tag."""
    return {
        # Terminal Transaction Qualifiers (TTQ) (tag 9F66)
        # Byte 1 (0x34): qVSDC, contact chip and online PIN supported,
        #                signature not supported.
        # Byte 2, bit 7 (mask 0x40): terminal requires CVM.
        # 0x00 = terminal does not require CVM for this transaction.
        # 0x40 = terminal requires CVM for this transaction.
        # Other bits in byte 2 have separate meanings.
        #
        # Examples:
        # bytes([0x34, 0x00, 0x00, 0x00]) → terminal does not require CVM
        # bytes([0x34, 0x40, 0x00, 0x00]) → terminal requires CVM
        #

        0x9F66: bytes([0x34, 0x00, 0x00, 0x00]),
        0x9F02: bytes.fromhex("000000000100"),     # amount 1.00
        0x9F03: bytes(6),                          # other amount 0
        0x9F1A: bytes.fromhex("0840"),             # country: USA
        0x95:   bytes(5),                          # TVR all zeros
        0x5F2A: bytes.fromhex("0840"),             # currency: USD
        0x9A:   bytes.fromhex(datetime.date.today().strftime("%y%m%d")),
        0x9C:   bytes([0x00]),                     # transaction type: purchase
        0x9F37: os.urandom(4),                     # unpredictable number
    }


def build_dol_data(dol_items):
    values = terminal_values()
    out = b""
    for tag, length in dol_items:
        # Does the tag have a length of zero?
        # If so skip it
        if length == 0:
            continue
        value = values.get(tag, bytes(length))     # unknown tags -> zero filled
        # For positive lengths, left-pad short values or retain the rightmost bytes.
        if len(value) != length:
            value = value.rjust(length, b"\x00")[-length:]
        out += value
    return out


# --------------------------------------------------
# EMV data object decoders
# --------------------------------------------------
# Interpret individual EMV data objects independently of presentation.

def decode_terminal_value(tag, value, currency):
    """Interpret recorded PDOL values independently of presentation."""

    digits = value.hex().upper()

    if tag in (0x9F02, 0x9F03) and digits.isdigit():
        if currency == bytes.fromhex("0840"):
            return f"USD {int(digits) // 100}.{int(digits) % 100:02d}"
        return f"Numeric amount {digits}; scale depends on the currency exponent."

    if tag == 0x5F2A and digits == "0840":
        return "Currency code 840 — US dollar (USD)"

    if tag == 0x9F1A and digits == "0840":
        return "Country code 840 — United States"

    if tag == 0x9A and len(value) == 3:
        return f"YY/MM/DD — {digits[:2]}/{digits[2:4]}/{digits[4:]}"

    if tag == 0x9C and value == b"\x00":
        return "Purchase"

    if tag == 0x9F37:
        return "Terminal-generated unpredictable number used in card processing."

    if tag == 0x95:
        return "Terminal verification result flags supplied at this point."

    return DOL_NAMES.get(tag, "Recorded terminal data")

def decode_ttq(ttq):
    """Decode four recorded TTQ bytes using Visa bit definitions.

    Byte 1 bit 7 (0x40) is reserved, not the qVSDC flag.
    Shared by callers that need to interpret recorded Visa TTQ values.
    """
    if len(ttq) != 4:
        raise ValueError("Visa TTQ must contain exactly 4 bytes.")
    definitions = (
        (0, 0x80, "MSD supported"),
        (0, 0x20, "qVSDC supported"),
        (0, 0x10, "Contact chip supported"),
        (0, 0x08, "Offline-only reader"),
        (0, 0x04, "Online PIN supported"),
        (0, 0x02, "Signature supported"),
        (0, 0x01, "Offline data authentication for online authorizations supported"),
        (1, 0x80, "Online cryptogram required"),
        (1, 0x40, "CVM required"),
        (1, 0x20, "Contact chip offline PIN supported"),
        (2, 0x80, "Issuer update processing supported"),
        (2, 0x40, "Consumer device CVM supported"),
    )
    return {
        label: bool(ttq[byte] & mask)
        for byte, mask, label in definitions
    }

def decode_ctq(ctq):
    """Decode two recorded CTQ bytes using Visa bit definitions."""

    if len(ctq) != 2:
        raise ValueError("Visa CTQ must contain exactly 2 bytes.")

    definitions = (
        (0, 0x80, "Online PIN required"),
        (0, 0x40, "Signature required"),
        (1, 0x80, "Consumer device verification performed"),
    )

    return {
        label: bool(ctq[byte] & mask)
        for byte, mask, label in definitions
    }


def decode_cid(cid):
    """Decode the cryptogram type from a recorded CID byte."""

    if len(cid) != 1:
        raise ValueError("CID must contain exactly 1 byte.")

    cryptogram_type = cid[0] & 0xC0

    meanings = {
        0x00: "AAC — card declines the transaction.",
        0x40: "TC — card indicates offline approval.",
        0x80: "ARQC — card requests online authorization.",
        0xC0: "Reserved cryptogram type.",
    }

    return {
        "cryptogram_type": cryptogram_type,
        "meaning": meanings[cryptogram_type],
        "online_authorization_requested": cryptogram_type == 0x80,
    }

def decode_afl(afl):
    """Return AFL entries as (SFI, first, last, offline count) tuples."""
    if len(afl) % 4:
        raise ValueError("The AFL does not contain complete four-byte entries.")
    return [(afl[i] >> 3, afl[i + 1], afl[i + 2], afl[i + 3])
            for i in range(0, len(afl), 4)]

def sanitize_pan(resp):
    """
    Mask all but the last four PAN digits in a response.
    """
    resp = resp.copy()
    raw_response = bytes(resp)

    tlv_items = Tlv.parse(raw_response)

    tag_57 = find_tag(tlv_items, 0x57)

    if tag_57 is not None:
        position = raw_response.find(tag_57)

        if position != -1:
            # Mask the first 12 PAN digits (6 bytes).
            resp[position:position + 6] = [0] * 6

    return resp

def parse_track2(data):
    """Parse tag 57: Track 2 Equivalent Data."""
    track2 = data.hex().upper()

    # Remove the optional trailing padding nibble.
    if track2.endswith("F"):
        track2 = track2[:-1]

    pan, separator, remainder = track2.partition("D")

    if (
        not separator
        or not pan.isdigit()
        or not 1 <= len(pan) <= 19
        or len(remainder) < 7
        or not remainder.isdigit()
    ):
        raise ValueError("Malformed Track 2 Equivalent Data (tag 57).")

    expiration = remainder[:4]
    if not 1 <= int(expiration[2:4]) <= 12:
        raise ValueError("Invalid expiration month in tag 57.")

    return {
        "PAN": pan,
        "Expiration": expiration,  # YYMM
        "Service Code": remainder[4:7],
        "Discretionary Data": remainder[7:],
    }


# --------------------------------------------------
# Recorded exchange interpretation
# --------------------------------------------------

def decode_ppse_command(exchange):
    """Return the recorded SELECT PPSE command fields."""
    command = bytes.fromhex(exchange["transmit"])
    data_length = command[4]
    directory = command[5:5 + data_length].decode("ascii", errors="replace")
    fields = [
        ("CLA", f"{command[0]:02X}", "Command class"),
        ("INS", f"{command[1]:02X}", "SELECT — select a directory or application"),
        ("P1", f"{command[2]:02X}", "Select by name"),
        ("P2", f"{command[3]:02X}",
         "First or only occurrence; request file control information"),
        ("Lc", f"{data_length:02X}", f"{data_length} bytes of command data"),
        ("Data", directory, "Contactless payment application directory"),
    ]
    if len(command) == 6 + data_length:
        le = command[-1]
        fields.append(("Le", f"{le:02X}", f"Up to {le or 256} response data bytes"))

    return fields


def decode_ppse_response(exchange):
    """Return application labels, identifiers and priorities from PPSE."""
    items = Tlv.parse(bytes.fromhex(exchange["receive"]))
    applications = []
    for application in find_all(items, 0x61):
        aid = find_tag(application, 0x4F)
        label = find_tag(application, 0x50)
        priority = find_tag(application, 0x87)
        applications.append({
            "label": label.decode("ascii", errors="replace") if label else "Not supplied",
            "aid": aid.hex(" ").upper() if aid else "Not supplied",
            "priority": (str(priority[0] & 0x0F) if priority[0] & 0x0F
                         else "No priority assigned") if priority else None,
        })
    return applications


def decode_select_aid_response(exchange, aid):
    """Return selected application fields and requested PDOL."""
    items = Tlv.parse(bytes.fromhex(exchange["receive"]))
    rows = [("Requested AID", aid.hex(" ").upper())]
    for tag, name in (
        (0x84, "Returned application name (84)"),
        (0x50, "Application label (50)"),
        (0x5F2D, "Language preference (5F2D)"),
    ):
        value = find_tag(items, tag)
        if value is not None:
            display = value.hex(" ").upper()
            if tag == 0x50:
                display = value.decode("ascii", errors="replace")
            if tag == 0x5F2D:
                text = value.decode("ascii", errors="replace")
                display = ", ".join(text[i:i + 2] for i in range(0, len(text), 2))
            rows.append((name, display))
    pdol = parse_dol(find_tag(items, 0x9F38) or b"")
    return rows, pdol


def describe_dol(pdol):
    """Return labeled DOL rows and total byte count."""
    return [(f"{tag:X}", DOL_NAMES.get(tag, "Unlisted data object"), length)
            for tag, length in pdol], sum(n for _, n in pdol)


def decode_gpo_command(command_data, selection):
    """Match template 83 to the preceding successful selection's PDOL."""
    values = find_tag(Tlv.parse(command_data), 0x83)
    if values is None:
        raise ValueError("The GPO command does not contain template 83.")
    result = {"visa": False, "fields": [], "message": ""}
    if selection is None or not successful_response(selection):
        result["message"] = ("The preceding successful SELECT AID exchange is unavailable. "
                             "The recorded command bytes are shown above.")
        return result
    selected_data, _ = decode_command_fields(selection)
    result["visa"] = selected_data.startswith(bytes.fromhex("A0 00 00 00 03"))
    selected_tlv = Tlv.parse(bytes.fromhex(selection["receive"]))
    pdol = parse_dol(find_tag(selected_tlv, 0x9F38) or b"")
    expected = sum(length for _, length in pdol)
    if len(values) != expected:
        result["message"] = (f"The PDOL requests {expected} bytes, but template 83 contains "
                             f"{len(values)} bytes. Field values cannot be matched reliably.")
        return result
    fields = []
    offset = 0
    for tag, length in pdol:
        fields.append((tag, length, values[offset:offset + length]))
        offset += length
    currency = {tag: value for tag, _, value in fields}.get(0x5F2A)
    result["message"] = (f"{len(values)} recorded bytes, matched to the PDOL from the "
                         "preceding SELECT AID response.")
    result["matched"] = True
    for tag, length, value in fields:
        meaning = decode_terminal_value(tag, value, currency)
        if tag == 0x9F66 and result["visa"]:
            meaning = (decode_ttq(value) if len(value) == 4 else
                       f"Cannot decode Visa TTQ: expected 4 bytes, recorded {len(value)}.")
        result["fields"].append((f"{tag:X}", DOL_NAMES.get(tag, "Unlisted data object"),
                                 length, value.hex(" ").upper(), meaning))
    return result


def decode_gpo_response(exchange, visa):
    """Return response template, interpreted rows, AFL and authorization flag."""
    items = Tlv.parse(bytes.fromhex(exchange["receive"]))
    compact = find_tag(items, 0x80)
    aip = find_tag(items, 0x82)
    afl = find_tag(items, 0x94)
    if compact is not None:
        if len(compact) < 2:
            raise ValueError("Response template 80 is missing its two-byte AIP.")
        aip, afl = compact[:2], compact[2:]
        template = 0x80
    else:
        template = 0x77
    rows = []
    if aip is not None:
        rows.append(("82", "Application Interchange Profile (AIP)", aip.hex(" ").upper(),
                     "Flags describing the application's processing capabilities."))
    cid = find_tag(items, 0x9F27)
    decoded_cid = decode_cid(cid) if cid else None
    if decoded_cid:
        rows.append(("9F27", "Cryptogram Information Data", cid.hex(" ").upper(),
                     decoded_cid["meaning"]))
    for tag, name, meaning in (
        (0x9F26, "Application cryptogram", "Card-generated cryptographic value for transaction authentication."),
        (0x9F10, "Issuer Application Data", "Issuer-specific information used during transaction processing."),
    ):
        value = find_tag(items, tag)
        if value is not None:
            rows.append((f"{tag:X}", name, value.hex(" ").upper(), meaning))
    atc = find_tag(items, 0x9F36)
    if atc is not None:
        rows.append(("9F36", "Application Transaction Counter", atc.hex(" ").upper(),
                     f"Card application counter: {int.from_bytes(atc, 'big')}"))
    ctq = find_tag(items, 0x9F6C)
    if visa and ctq is not None and len(ctq) == 2:
        rows.append(("9F6C", "Card Transaction Qualifiers (Visa)", ctq.hex(" ").upper(), decode_ctq(ctq)))
    return {"template": template, "rows": rows, "afl": decode_afl(afl or b""),
            "online_authorization_requested": bool(decoded_cid and decoded_cid["online_authorization_requested"])}


def decode_read_record_command(exchange):
    """Decode a short READ RECORD command APDU."""

    command = bytes.fromhex(exchange["transmit"])

    if len(command) != 5 or command[1] != 0xB2:
        raise ValueError("Invalid READ RECORD command.")

    cla, ins, p1, p2, le = command

    record_number = p1
    sfi = p2 >> 3
    reference_control = p2 & 0x07

    if reference_control != 0x04:
        raise ValueError("Unsupported READ RECORD reference control.")

    if not 1 <= sfi <= 30 or record_number == 0:
        raise ValueError("Invalid SFI or record number.")

    rows = [
        ("CLA", f"{cla:02X}", "Command class"),
        ("INS", f"{ins:02X}", "READ RECORD"),
        ("P1", f"{p1:02X}", f"Record number {record_number}"),
        ("P2", f"{p2:02X}", f"Short File Identifier (SFI) {sfi}"),
        ("Le", f"{le:02X}", f"Up to {le or 256} response data bytes"),
    ]

    return {
        "sfi": sfi,
        "record_number": record_number,
        "rows": rows,
    }

def decode_read_record_response(exchange):
    """Identify data elements returned by READ RECORD."""

    items = Tlv.parse(bytes.fromhex(exchange["receive"]))
    record = find_tag(items, 0x70)

    if not isinstance(record, list):
        raise ValueError("Response template 70 was not found.")

    rows = []

    for tag, value in record:

        name, meaning = RECORD_TAGS.get(
            tag,
            (
                "Unrecognized data element",
                "May require payment application-specific interpretation."
            )
        )

        if isinstance(value, list):
            rows.append((
                f"{tag:X}",
                name,
                "—",
                "Constructed TLV",
                meaning,
            ))
            continue

        recorded_hex = value.hex(" ").upper()

        # Do not duplicate sensitive account data in decoded tables.
        if tag in (0x56, 0x57, 0x5A, 0x9F6B):
            recorded_hex = "[Account data omitted]"

        # Translate straightforward date values.
        if tag in (0x5F24, 0x5F25) and len(value) == 3:
            digits = value.hex().upper()
            if digits.isdigit():
                meaning = (
                    f"{meaning} "
                    f"YY/MM/DD: {digits[:2]}/{digits[2:4]}/{digits[4:]}"
                )

        # Translate common country and currency codes.
        if tag == 0x5F28 and value == bytes.fromhex("0840"):
            meaning = "Country code 840 — United States"

        if tag == 0x9F42 and value == bytes.fromhex("0840"):
            meaning = "Currency code 840 — US dollar (USD)"

        rows.append((
            f"{tag:X}",
            name,
            len(value),
            recorded_hex,
            meaning,
        ))

    return rows

def extract_card_data(steps):
    """Return the first decoded card-data record, with account number masked."""
    for step in steps:
        if step.get("kind") != "exchange":
            continue
        exchange = step["exchange"]
        name = exchange.get("name", "")
        if not (name == "GET PROCESSING OPTIONS" or name.startswith("READ RECORD")):
            continue
        if not successful_response(exchange):
            continue
        items = Tlv.parse(bytes.fromhex(exchange.get("receive", "")))
        tag_57 = find_tag(items, 0x57)
        if tag_57 is None:
            continue
        track2 = parse_track2(tag_57)
        pan = track2["PAN"]
        expiration = track2["Expiration"]
        return {"source": name, "rows": [
            ("Account number", "*" * max(0, len(pan) - 4) + pan[-4:]),
            ("Expiration (YY/MM)", f"{expiration[:2]}/{expiration[2:]}"),
            ("Service code", track2["Service Code"]),
        ]}
    return None


# --------------------------------------------------
# Command-line presentation
# --------------------------------------------------
# Existing console helpers used by card_reader.py and notebooks.

def print_tlv(items, indent=0):
    """Print nested TLV items, showing leaf values in hexadecimal."""
    for tag, value in items:
        tag_hex = f"{tag:X}"

        if isinstance(value, list):
            print(" " * indent + f"Tag: {tag_hex}")
            print_tlv(value, indent + 4)
        else:
            print(" " * indent +
                  f"Tag: {tag_hex:6} Value: {value.hex(' ').upper()}")


def show_ttq_values(terminal_values):
    """Print selected TTQ capabilities and the CVM requirement."""
    print("Terminal Transaction Qualifiers (TTQ) values.")
    print("What the terminal supports, what the terminal requires. ")
    ttq = terminal_values[0x9F66]
    capabilities = [
        (0x20, "qVSDC (quick Visa Smart Debit/Credit)"),
        (0x10, "Contact chip"),
        (0x04, "Online PIN"),
        (0x02, "Signature"),
    ]
    for mask, label in capabilities:
        status = "supported" if ttq[0] & mask else "not supported"
        print(f"- {label}: {status}")
    if ttq[1] & 0x40:
        print("- CVM required for this transaction")
    else:
        print("- CVM required flag clear")


def explain_gpo(gpo_tlv):
    """Explain selected GPO fields for the Visa application."""
    print("\nInterpretation:")

    cid = find_tag(gpo_tlv, 0x9F27)

    if cid is not None:
        if len(cid) != 1:
            print("  9F27: Unexpected length; expected 1 byte.")
        else:
            decoded = decode_cid(cid)

            print(
                f"  9F27 = {cid.hex(' ').upper()}: "
                f"{decoded['meaning']}"
            )

    ctq = find_tag(gpo_tlv, 0x9F6C)

    if ctq is None:
        print("  CTQ (9F6C) not returned.")
    elif len(ctq) != 2:
        print("  9F6C: Unexpected length; expected 2 bytes.")
    else:
        decoded = decode_ctq(ctq)

        print(f"  CTQ (9F6C): {ctq.hex(' ').upper()}")

        for description, enabled in decoded.items():
            print(f"    {description}: {enabled}")

        print("    These are verification flags, not a CVM List.")