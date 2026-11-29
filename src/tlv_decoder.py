#!/usr/bin/env python
# coding: utf-8


import sys
import os
import datetime
from pathlib import Path

project_root = Path.cwd().parent
sys.path.insert(0, str(project_root))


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


# Display nested tags recursively; leaf values are shown in hexadecimal.
def print_tlv(items, indent=0):
    for tag, value in items:
        tag_hex = f"{tag:X}"

        if isinstance(value, list):
            print(" " * indent + f"Tag: {tag_hex}")
            print_tlv(value, indent + 4)
        else:
            print(" " * indent +
                  f"Tag: {tag_hex:6} Value: {value.hex(' ').upper()}")


# Decode the PDOL entries
# `parse_dol` reads each tag (including multi-byte tags) and
# its one-byte requested length.
# It assumes well-formed input and does not check for truncated entries.
# The next display uses a partial name dictionary,
# so “Unknown” means that a descriptive name is unavailable in that dictionary.
# It prints the requested lengths and their sum. An absent or empty PDOL produces
# an empty list and a total of zero.


def parse_dol(data):
    """Parse a Data Object List into [(tag, length), ...]."""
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

def show_ttq_values(terminal_values):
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


# Interpret the processing-options response
# If the GPO command receives a status `90 00`,
# the next step is to parse the GPO response.
# In template `80`, the first two value bytes hold the
# **Application Interchange Profile (AIP)** and
# the remainder holds the **Application File Locator (AFL)**.
# In template `77`, the code finds them under tags `82` and `94`.
# The AIP is displayed as hexadecimal. Each four-byte AFL entry gives a
# short file identifier (SFI), first and last record numbers, and a count of records
# used for offline data authentication. The code extracts the SFI by shifting
# the first byte right by three and prints these references;
# it assumes complete four-byte entries.


def explain_gpo(gpo_tlv):
    """Explain selected GPO fields for the Visa application."""
    print("\nInterpretation:")

    cid = find_tag(gpo_tlv, 0x9F27)
    if cid is not None:
        if len(cid) != 1:
            print("  9F27: Unexpected length; expected 1 byte.")
        else:
            # The top two bits identify the cryptogram type.
            cryptogram_type = cid[0] & 0xC0
            meaning = {
                0x00: "AAC — card declines the transaction.",
                0x40: "TC — card indicates offline approval.",
                0x80: "ARQC — card requests online authorization.",
                0xC0: "Reserved cryptogram type.",
            }[cryptogram_type]

            print(f"  9F27 = {cid.hex(' ').upper()}: {meaning}")

    ctq = find_tag(gpo_tlv, 0x9F6C)

    if ctq is None:
        print("  CTQ (9F6C) not returned.")
    elif len(ctq) != 2:
        print("  9F6C: Unexpected length; expected 2 bytes.")
    else:
        byte1, byte2 = ctq

        print(f"  CTQ (9F6C): {ctq.hex(' ').upper()}")
        print("    Online PIN required:",
              bool(byte1 & 0x80))
        print("    Signature required:",
              bool(byte1 & 0x40))
        print("    Consumer Device CVM performed:",
              bool(byte2 & 0x80))
        print("    These are verification flags, not a CVM List.")


def decode_ttq(ttq):
    """Decode Visa Terminal Transaction Qualifiers (tag 9F66)."""

    if len(ttq) != 4:
        raise ValueError("TTQ must contain exactly 4 bytes")

    definitions = [
        (0, 0x80, "MSD supported"),
        (0, 0x40, "qVSDC supported"),
        (0, 0x20, "Contact chip supported"),
        (0, 0x10, "Offline-only reader"),
        (0, 0x08, "Online PIN supported"),
        (0, 0x04, "Signature supported"),
        (0, 0x01, "Offline data authentication supported"),
        (1, 0x80, "Online cryptogram required"),
        (1, 0x40, "CVM required"),
        (1, 0x20, "Contact chip offline PIN supported"),
        (2, 0x80, "Issuer update processing supported"),
        (2, 0x40, "Consumer device CVM supported"),
    ]

    return {
        description: bool(ttq[byte] & mask)
        for byte, mask, description in definitions
    }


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
