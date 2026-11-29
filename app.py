
from dash import Dash, html, dcc, dash_table
from dash import Input, Output, callback

from src.log_reader  import list_logs 
from src.log_reader  import read_log 
from src.log_reader  import build_workflow
from src.log_reader  import get_application_label
from src.tlv_decoder import DOL_NAMES
from src.tlv_decoder import find_tag 
from src.tlv_decoder import find_all 
from src.tlv_decoder import parse_dol 
from src.tlv_decoder import parse_track2

from ber_tlv.tlv import Tlv


# Initialize Dash
app = Dash(__name__)
app.title = "Smart-Card Explorer"

# --------------------------------------------------
# Styles
# --------------------------------------------------

HEADER_STYLE = {
    "backgroundColor": "#172B4D",
    "color": "white",
    "padding": "20px",
    "fontSize": "24px",
    "margin": "0 0 20px",
    "borderRadius": "8px",
}

TAB_STYLE = {
    "backgroundColor": "#344563",
    "color": "white",
    "padding": "12px",
}

SELECTED_TAB_STYLE = {
    "backgroundColor": "#007BFF",
    "color": "white",
    "padding": "12px",
    "fontWeight": "bold",
}

CONTENT_STYLE = {
    "backgroundColor": "#F4F6F9",
    "padding": "20px",
    "color": "#172B4D",
    "fontFamily": "Arial, sans-serif",
    "minHeight": "100vh",
}


def serve_layout():
    # Get available log files
    log_files = list_logs()

    # Add the application label to each displayed filename
    log_filenames_aug = []

    for filename in log_files:
        records = read_log(filename)
        application_label = get_application_label(records)

        if application_label is not None:
            display_text = f"{filename} — {application_label}"
        else:
            display_text = filename

        log_filenames_aug.append({"label": display_text,"value": filename,})

    
    # Initially select the most recent log file
    selected_log = None

    if log_files:
        selected_log = log_files[-1]


    # Define application layout
    return html.Div([

        html.H1("Smart Card Explorer",style=HEADER_STYLE),

        html.H2("Smart-Card Explorer — Contactless",style={"textAlign": "center"}),

        html.Img(
            src=app.get_asset_url("card-terminal-interaction.svg"),
            style={"width": "100%", "maxWidth": "1200px"},
            alt="Commands and responses between a card and simulated terminal",),


        dcc.Tabs(id="main-tabs",value="logs",
            children=[

                dcc.Tab(
                    label="Communication",
                    value="communication",
                    style=TAB_STYLE,
                    selected_style=SELECTED_TAB_STYLE,
                    children=[
                        dcc.Store(id="workflow-data", data=[]),
                        html.Div([
                            html.Aside([
                                html.H3("Communication Workflow"),
                                html.P(id="workflow-session"),
                                dcc.RadioItems(
                                    id="workflow-selector",
                                    options=[],
                                    value=None,
                                    className="workflow-steps",
                                ),
                            ], className="workflow-panel"),
                            html.Section(
                                id="exchange-details",
                                className="exchange-panel",
                            ),
                        ], className="communication-layout"),
                    ],
                ),

                dcc.Tab(
                    label="Card Data",
                    value="card-data",
                    style=TAB_STYLE,
                    selected_style=SELECTED_TAB_STYLE,
                    children=[
                        html.Div(id="card-data-details"),
                    ],
                ),

                dcc.Tab(
                    label="Reader",
                    value="reader",
                    style=TAB_STYLE,
                    selected_style=SELECTED_TAB_STYLE,
                    children=[
                        html.Div(
                            id="reader-details",
                            className="communication-layout",
                            style={"gridTemplateColumns": "1fr"},
                        ),
                    ],
                ),

                dcc.Tab(
                    label="Logs",
                    value="logs",
                    style=TAB_STYLE,
                    selected_style=SELECTED_TAB_STYLE,
                    children=[

                        html.H3("Card Reader Log"),

                        html.Label("Log File"),

                        dcc.Dropdown(
                            id="log-selector",
                            options=log_filenames_aug,
                            value=selected_log,
                            clearable=False
                        ),

                        html.Hr(),

                        dash_table.DataTable(
                            id="log-table",

                            columns=[
                                {"name": "Timestamp", "id": "ts"},
                                {"name": "Type", "id": "type"},
                                {"name": "Data", "id": "data"},
                                {"name": "Status", "id": "status"}
                            ],

                            data=[],

                            style_table={
                                "overflowX": "auto"
                            },

                            style_cell={
                                "textAlign": "left",
                                "padding": "8px",
                                "whiteSpace": "normal",
                                "height": "auto",
                                "backgroundColor": "white",
                                "color": "#172B4D",
                                "border": "1px solid #dce2ea",
                                "fontFamily": "Arial, sans-serif",
                            },

                            style_header={
                                "fontWeight": "bold",
                                "backgroundColor": "#172B4D",
                                "color": "white",
                            },
                            style_cell_conditional=[
                                {"if": {"column_id": column},
                                 "fontFamily": "Consolas, monospace"}
                                for column in ("data", "status")
                            ],
                            style_data_conditional=[
                                {"if": {"filter_query": '{type} = "command"'},
                                 "backgroundColor": "#EEF4FF", "color": "#0052CC"},
                                {"if": {"filter_query": '{type} = "response"'},
                                 "backgroundColor": "#EDF9F8", "color": "#006F75"},
                                {"if": {"filter_query": '{type} = "error"'},
                                 "backgroundColor": "#FDECEE", "color": "#B42332"},
                                {"if": {"filter_query": '{status} != "" && {status} != "90 00"',
                                        "column_id": "status"},
                                 "backgroundColor": "#FDECEE", "color": "#B42332"},
                                {"if": {"filter_query": '{status} contains "62 " || {status} contains "63 "',
                                        "column_id": "status"},
                                 "backgroundColor": "#FFF3CD", "color": "#795600"},
                                {"if": {"filter_query": '{status} = "90 00"',
                                        "column_id": "status"},
                                 "backgroundColor": "#E6F4EA", "color": "#176A37",
                                 "fontWeight": "bold"},
                            ],

                            page_size=15
                        )
                    ]
                )
            ]
        )
    ], style=CONTENT_STYLE)


app.layout = serve_layout


# Convert JSONL records into table rows
def format_records(records):

    rows = []

    for record in records:

        # Collect the record's data fields
        details = []

        for key, value in record.items():

            if key not in ("ts", "type", "sw1", "sw2"):
                details.append(f"{key}: {value}")

        data = " | ".join(details)

        # Format status words
        status = ""

        if "sw1" in record and "sw2" in record:
            status_byte_1 = int(record["sw1"], 16)
            status_byte_2 = int(record["sw2"], 16)
            status = f"{status_byte_1:02X} {status_byte_2:02X}"

        row = {
            "ts": record.get("ts", ""),
            "type": record.get("type", ""),
            "data": data,
            "status": status
        }

        rows.append(row)

    return rows



def describe_ppse(exchange):
    """Explain the SELECT PPSE exchange using its recorded bytes."""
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

    cell_style = {
        "padding": "8px 12px",
        "textAlign": "left",
        "borderBottom": "1px solid #dce2ea",
        "overflowWrap": "anywhere",
    }
    rows = [
        html.Tr([html.Td(value, style=cell_style) for value in field])
        for field in fields
    ]
    content = [
        html.P(
            "The terminal selects the Proximity Payment System Environment (PPSE) "
            "to discover the payment applications available for contactless use."
        ),
        html.H5("Decoded command"),
        html.Table([
            html.Thead(html.Tr([
                html.Th(label, style=cell_style)
                for label in ("Field", "Value", "Meaning")
            ])),
            html.Tbody(rows),
        ], style={"width": "100%", "borderCollapse": "collapse"}),
        html.H5("What the card returned"),
    ]

    status = (int(exchange["sw1"], 16), int(exchange["sw2"], 16))
    if status != (0x90, 0x00):
        content.append(html.P(
            "The card did not report successful completion of SELECT PPSE."
        ))
        return content

    items = Tlv.parse(bytes.fromhex(exchange["receive"]))
    applications = find_all(items, 0x61)
    content.append(html.P(
        f"SELECT PPSE completed successfully. "
        f"The response contains {len(applications)} payment application entries."
    ))
    for application in applications:
        aid = find_tag(application, 0x4F)
        label = find_tag(application, 0x50)
        priority = find_tag(application, 0x87)
        fields = [
            html.Li("Application label — " + (
                label.decode("ascii", errors="replace") if label else "Not supplied"
            )),
            html.Li("Application identifier (AID) — " + (
                aid.hex(" ").upper() if aid else "Not supplied"
            )),
        ]
        if priority:
            rank = priority[0] & 0x0F
            priority_text = str(rank) if rank else "No priority assigned"
            fields.append(html.Li(f"Selection priority — {priority_text}"))
        content.append(html.Ul(fields))
    content.append(html.P(
        "The terminal uses these application entries to choose an application "
        "it supports. The next SELECT AID exchange selects that application."
    ))
    return content


def decoded_table(headers, rows):
    """Render decoded values consistently across exchanges."""
    cell_style = {
        "padding": "8px 12px",
        "textAlign": "left",
        "borderBottom": "1px solid #dce2ea",
        "overflowWrap": "anywhere",
        "verticalAlign": "top",
    }
    column_styles = [
        {
            **cell_style,
            **({"minWidth": "60px", "whiteSpace": "nowrap", "overflowWrap": "normal"}
               if header == "Tag" else
               {"minWidth": "300px", "whiteSpace": "nowrap", "overflowWrap": "normal"}
               if header == "Field" else
               {"minWidth": "64px", "whiteSpace": "nowrap", "overflowWrap": "normal"}
               if header == "Bytes" else
               {"minWidth": "140px", "whiteSpace": "normal", "overflowWrap": "normal"}
               if header == "Recorded hex" else {}),
        }
        for header in headers
    ]
    return html.Table([
        html.Thead(html.Tr([
           html.Th(header, style={
                **column_styles[index],
                "whiteSpace": "nowrap",
                "overflowWrap": "normal",
                "wordBreak": "normal",
                })
            for index, header in enumerate(headers)
        ])),
        html.Tbody([
            html.Tr([
                html.Td(value, style=column_styles[index])
                for index, value in enumerate(row)
            ])
            for row in rows
        ]),
    ], style={"width": "100%", "borderCollapse": "collapse"})


def command_fields(exchange):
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
    return data, decoded_table(("Field", "Value", "Meaning"), rows)


def successful_response(exchange):
    return (
        int(exchange["sw1"], 16), int(exchange["sw2"], 16)
    ) == (0x90, 0x00)


def describe_select_aid(exchange):
    aid, command_table = command_fields(exchange)
    content = [
        html.P(
            "The terminal selects a payment application using its application "
            "identifier (AID). The card returns information about that application "
            "and the terminal data it needs to begin processing."
        ),
        html.H5("Decoded command"),
        command_table,
        html.H5("Selected application"),
    ]
    if not successful_response(exchange):
        content.append(html.P(
            "The card did not report successful application selection."
        ))
        return content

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
    content.append(decoded_table(("Field", "Recorded value"), rows))

    pdol = parse_dol(find_tag(items, 0x9F38) or b"")
    content.append(html.H5("Terminal data requested — PDOL (9F38)"))
    if pdol:
        content.extend([
            html.P(
                "The Processing Options Data Object List specifies each field "
                "and its byte length. The terminal supplies the values in this "
                "same order in GET PROCESSING OPTIONS."
            ),
            decoded_table(
                ("Tag", "Requested field", "Bytes"),
                [
                    (f"{tag:X}", DOL_NAMES.get(tag, "Unlisted data object"), length)
                    for tag, length in pdol
                ],
            ),
            html.P(f"Total requested data length: {sum(n for _, n in pdol)} bytes."),
        ])
    else:
        content.append(html.P(
            "No PDOL fields were requested. The terminal can send an empty "
            "PDOL command template (83 00) in GET PROCESSING OPTIONS."
        ))
    return content


def decode_ttq(ttq):
    """Decode four recorded TTQ bytes using Visa bit definitions.

    Byte 1 bit 7 (0x40) is reserved, not the qVSDC flag.
    Keep this decoder local so app.py does not depend on an older decoder
    with shifted masks in src.tlv_decoder.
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


def describe_terminal_value(tag, value, currency, visa):
    """Interpret selected recorded PDOL values, retaining raw bytes in the table."""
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
    if tag == 0x9F66 and visa:
        return display_ttq(value)
    return DOL_NAMES.get(tag, "Recorded terminal data")

def display_ttq(ttq):
    """Render Visa TTQ in the template 83 Meaning cell beside its raw bytes."""
    if len(ttq) != 4:
        return html.P(
            f"Cannot decode Visa TTQ: expected 4 bytes, recorded {len(ttq)}."
        )
    decoded = decode_ttq(ttq)
    return html.Div([
        html.Ul([
            html.Li(f"{description}: {'Yes' if enabled else 'No'}")
            for description, enabled in decoded.items()
        ]),
    ])


def describe_gpo(exchange, selection):
    command_data, command_table = command_fields(exchange)
    content = [
        html.P(
            "GET PROCESSING OPTIONS starts processing for the selected application. "
            "The terminal supplies the data requested by the card's PDOL. "
            "The response describes how processing should proceed."
        ),
        html.H5("Decoded command"),
        command_table,
        html.H5("Terminal values sent — command template 83"),
    ]
    values = find_tag(Tlv.parse(command_data), 0x83)
    if values is None:
        raise ValueError("The GPO command does not contain template 83.")

    visa = False
    if selection is None or not successful_response(selection):
        content.append(html.P(
            "The preceding successful SELECT AID exchange is unavailable. "
            "The recorded command bytes are shown above."
        ))
    else:
        selected_data, _ = command_fields(selection)
        visa = selected_data.startswith(bytes.fromhex("A0 00 00 00 03"))
        selected_tlv = Tlv.parse(bytes.fromhex(selection["receive"]))
        pdol = parse_dol(find_tag(selected_tlv, 0x9F38) or b"")
        expected = sum(length for _, length in pdol)
        if len(values) != expected:
            content.append(html.P(
                f"The PDOL requests {expected} bytes, but template 83 contains "
                f"{len(values)} bytes. Field values cannot be matched reliably."
            ))
        else:
            fields = []
            offset = 0
            for tag, length in pdol:
                fields.append((tag, length, values[offset:offset + length]))
                offset += length
            currency = dict((tag, value) for tag, _, value in fields).get(0x5F2A)
            content.append(html.P(
                f"{len(values)} recorded bytes, matched to the PDOL from the "
                "preceding SELECT AID response."
            ))
            if fields:
                content.append(decoded_table(
                    ("Tag", "Field", "Bytes", "Recorded hex", "Meaning"),
                    [
                        (
                            f"{tag:X}", DOL_NAMES.get(tag, "Unlisted data object"),
                            length, value.hex(" ").upper(),
                            describe_terminal_value(tag, value, currency, visa),
                        )
                        for tag, length, value in fields
                    ],
                ))
            else:
                content.append(html.P("The terminal sent an empty PDOL value."))

    content.append(html.H5("What the card returned"))
    if not successful_response(exchange):
        content.append(html.P(
            "The card did not report successful completion of GET PROCESSING OPTIONS."
        ))
        return content

    items = Tlv.parse(bytes.fromhex(exchange["receive"]))
    compact = find_tag(items, 0x80)
    aip = find_tag(items, 0x82)
    afl = find_tag(items, 0x94)
    if compact is not None:
        if len(compact) < 2:
            raise ValueError("Response template 80 is missing its two-byte AIP.")
        aip, afl = compact[:2], compact[2:]
        content.append(html.P(
            "Response template 80 contains the two-byte AIP followed by the AFL."
        ))
    else:
        content.append(html.P(
            "Response template 77 contains individually tagged card data."
        ))

    rows = []
    if aip is not None:
        rows.append((
            "82", "Application Interchange Profile (AIP)",
            aip.hex(" ").upper(),
            "Flags describing the application's processing capabilities.",
        ))
    cid = find_tag(items, 0x9F27)
    if cid:
        cryptogram_type = {
            0x00: "AAC — card declines the transaction.",
            0x40: "TC — card indicates offline approval.",
            0x80: "ARQC — card requests online authorization from the issuer.",
            0xC0: "Reserved cryptogram type.",
        }[cid[0] & 0xC0]
        rows.append((
            "9F27", "Cryptogram Information Data", cid.hex(" ").upper(),
            cryptogram_type,
        ))
    for tag, name, meaning in (
        (0x9F26, "Application cryptogram",
         "Card-generated cryptographic value for transaction authentication."),
        (0x9F10, "Issuer Application Data",
         "Issuer-specific information used during transaction processing."),
    ):
        value = find_tag(items, tag)
        if value is not None:
            rows.append((f"{tag:X}", name, value.hex(" ").upper(), meaning))
    atc = find_tag(items, 0x9F36)
    if atc is not None:
        rows.append((
            "9F36", "Application Transaction Counter", atc.hex(" ").upper(),
            f"Card application counter: {int.from_bytes(atc, 'big')}",
        ))
    ctq = find_tag(items, 0x9F6C)
    if visa and ctq is not None and len(ctq) == 2:
        flags = [
            ("Online PIN required", bool(ctq[0] & 0x80)),
            ("Signature required", bool(ctq[0] & 0x40)),
            ("Consumer device verification performed", bool(ctq[1] & 0x80)),
        ]
        rows.append((
            "9F6C", "Card Transaction Qualifiers (Visa)",
            ctq.hex(" ").upper(),
            html.Ul([
                html.Li(f"{label}: {'yes' if flag else 'no'}")
                for label, flag in flags
            ]),
        ))
    content.append(decoded_table(("Tag", "Field", "Recorded hex", "Meaning"), rows))
    if cid and cid[0] & 0xC0 == 0x80:
        content.append(html.P(
            "This response requests online authorization. Issuer authorization "
            "would be a later step in a merchant transaction."
        ))

    content.append(html.H5("Application records — AFL"))
    if afl:
        if len(afl) % 4:
            raise ValueError("The AFL does not contain complete four-byte entries.")
        content.append(decoded_table(
            ("Short file identifier", "First record", "Last record",
             "Records for offline authentication"),
            [
                (afl[i] >> 3, afl[i + 1], afl[i + 2], afl[i + 3])
                for i in range(0, len(afl), 4)
            ],
        ))
        content.append(html.P(
            "The Application File Locator identifies records the terminal can "
            "retrieve with READ RECORD."
        ))
    else:
        content.append(html.P(
            "No application records were identified by an AFL in this response."
        ))
    return content


def describe_exchange(exchange, preceding_steps):
    """Use the current recording as context for the selected exchange."""
    try:
        if exchange["name"] == "SELECT PPSE":
            return describe_ppse(exchange)
        if exchange["name"] == "SELECT AID":
            return describe_select_aid(exchange)
        if exchange["name"] == "GET PROCESSING OPTIONS":
            selection = None
            # A new card or directory selection starts a fresh application context.
            for step in preceding_steps:
                if step["kind"] == "event":
                    selection = None
                elif step["name"] == "SELECT PPSE":
                    selection = None
                elif step["name"] == "SELECT AID":
                    selection = step["exchange"]
            return describe_gpo(exchange, selection)
    except (ValueError, IndexError, TypeError) as error:
        return html.P(f"These recorded fields could not be decoded: {error}")
    return []



def reader_details(records, filename):
    """Present reader information from the selected recording."""
    readers = []
    selected = []
    atr_values = []
    detected = False
    started = ""
    completed = ""
    for record in records:
        if record.get("type") == "event":
            message = record.get("message", "")
            reader = record.get("reader")
            if reader and reader not in readers:
                readers.append(reader)
            if message == "Reader selected" and reader and reader not in selected:
                selected.append(reader)
            if message == "Card detected":
                detected = True
            atr = record.get("card_ATR")
            if atr and atr not in atr_values:
                atr_values.append(atr)
            if message == "Program started":
                started = record.get("ts", "")
            if message in ("Program ended", "Session completed"):
                completed = record.get("ts", "")

    reader_rows = [
        ("Selected reader", ", ".join(selected) or "Selected reader not recorded"),
        ("Available readers", html.Ul([
            html.Li(reader) for reader in readers
        ]) if readers else "No readers recorded"),
        ("Card detection", "Card detected during this recording"
         if detected or atr_values else "No card detection recorded"),
    ]
    session_rows = [
        ("Recording", filename),
        ("Session start", started or "Start time not recorded"),
        ("Session end", completed or "Session-end event not recorded"),
    ]
    atr_content = [html.P("No ATR recorded.")]
    if atr_values:
        atr_content = [
            html.P(
                "These are the Answer To Reset (ATR) bytes reported by the "
                "reader when the card connection was established."
            ),
            *[html.Pre(atr, className="apdu-bytes") for atr in atr_values],
        ]

    return html.Section([
        html.H3("Reader information from this recording"),
        html.P(
            "Select a log in the Logs tab to explore the reader and card "
            "connection recorded for that session."
        ),
        html.H5("Reader and card connection"),
        decoded_table(("Field", "Recorded information"), reader_rows),
        html.H5("ATR", style={"marginTop": "24px"}),
        *atr_content,
        html.H5("Session", style={"marginTop": "24px"}),
        decoded_table(("Field", "Recorded information"), session_rows),
    ], className="exchange-panel")

def card_data_details(steps):
    for step in steps:
        if step.get("kind") != "exchange":
            continue

        exchange = step["exchange"]
        name = exchange.get("name", "")

        if not (
            name == "GET PROCESSING OPTIONS"
            or name.startswith("READ RECORD")
        ):
            continue

        if not successful_response(exchange):
            continue

        try:
            response_tlv = Tlv.parse(
                bytes.fromhex(exchange.get("receive", ""))
            )

            tag_57 = find_tag(response_tlv, 0x57)
            if tag_57 is None:
                continue

            track2 = parse_track2(tag_57)

        except (ValueError, IndexError) as exc:
            return html.P(f"Cannot decode card data: {exc}")

        pan = track2["PAN"]
        masked_pan = "*" * max(0, len(pan) - 4) + pan[-4:]
        expiration = track2["Expiration"]

        return html.Div([
            html.H3("Card Data"),
            html.P(f"Source: {name} — tag 57"),
            decoded_table(
                ("Field", "Value"),
                [
                    ("Account number", masked_pan),
                    ("Expiration (YY/MM)",
                     f"{expiration[:2]}/{expiration[2:]}"),
                    ("Service code", track2["Service Code"]),
                ],
            ),
        ])

    return html.P(
        "No Track 2 Equivalent Data (tag 57) was found "
        "in the recorded GPO or READ RECORD responses."
    )

@callback(
    Output("log-table", "data"),
    Output("workflow-data", "data"),
    Output("workflow-selector", "options"),
    Output("workflow-selector", "value"),
    Output("workflow-session", "children"),
    Output("reader-details", "children"),
    Output("card-data-details", "children"),
    Input("log-selector", "value"),
)
def load_session(filename):
    if not filename:
        return (
            [],                         # 1: log-table
            [],                         # 2: workflow-data
            [],                         # 3: workflow-selector options
            None,                       # 4: workflow-selector value
            "Select a recording in Logs.",  # 5: workflow-session
            html.P(                     # 6: reader-details
                "Select a recording in Logs to view its reader information."
            ),
            html.P(                     # 7: card-data-details
                "Select a recording in Logs to view card data."
            ),
        )
    records = read_log(filename)
    steps = build_workflow(records)
    options = [
        {
            "label": html.Span([
                html.Strong(step["name"]),
                html.Small(step["ts"]),
            ], className="workflow-step"),
            "value": index,
        }
        for index, step in enumerate(steps)
    ]
    # Start with the first exchange, keeping its preceding card event visible.
    selected = next(
        (i for i, step in enumerate(steps) if step["kind"] == "exchange"),
        0 if steps else None,
    )

    return (
        format_records(records),
        steps,
        options,
        selected,
        filename,
        reader_details(records, filename),
        card_data_details(steps),
    )


@callback(
    Output("exchange-details", "children"),
    Input("workflow-selector", "value"),
    Input("workflow-data", "data"),
)
def show_workflow_step(selected, steps):
    if not steps:
        return html.P("This recording has no workflow steps to display.")
    if selected is None or not 0 <= selected < len(steps):
        return html.P("Select a workflow step.")

    step = steps[selected]
    if step["kind"] == "event":
        content = [
            html.H3(step["name"]),
            html.P(step["message"]),
            html.P(step["ts"], className="exchange-timestamp"),
        ]
        if "atr" in step:
            content.extend([
                html.H5("ATR"),
                html.Pre(step["atr"], className="apdu-bytes"),
            ])
        return content

    exchange = step["exchange"]
    sw1 = int(exchange["sw1"], 16)
    sw2 = int(exchange["sw2"], 16)
    status = f"{sw1:02X} {sw2:02X}"
    status_class = "status-other" if sw1 in (0x62, 0x63) else "status-error"
    if (sw1, sw2) == (0x90, 0x00):
        status += " (Success)"
        status_class = "status-success"

    return [
        html.H3(f"Exchange Details — {exchange['name']}"),
        html.Div([
            html.H5("Transmit — Terminal → Card"),
            html.P(exchange["command_ts"], className="exchange-timestamp"),
            html.Pre(exchange["transmit"], className="apdu-bytes"),
        ], className="command-panel"),
        html.Div([
            html.H5("Receive — Card → Terminal"),
            html.P(exchange["response_ts"], className="exchange-timestamp"),
            html.Pre(exchange["receive"], className="apdu-bytes"),
            html.H5(f"Status: {status}", className=status_class),
        ], className="response-panel"),
        html.Div(
            describe_exchange(exchange, steps[:selected]),
            className="decoded-details",
        ),
    ]


if __name__ == "__main__":
    app.run(debug=True)

