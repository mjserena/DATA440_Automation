
from dash import Dash, html, dcc, dash_table
from dash import Input, Output, callback

from src.log_reader  import list_logs
from src.log_reader  import read_log
from src.log_reader  import build_workflow
from src.log_reader  import get_application_label
from src.log_reader  import get_log_description
from src.decoder import successful_response
from src.decoder import decode_command_fields
from src.decoder import decode_ppse_command
from src.decoder import decode_ppse_response
from src.decoder import decode_select_aid_response
from src.decoder import describe_dol
from src.decoder import decode_gpo_command
from src.decoder import decode_gpo_response
from src.decoder import extract_card_data
from src.decoder import decode_read_record_command
from src.decoder import decode_read_record_response
from src.log_reader import extract_reader_details
from src.log_reader import preceding_selection
from src.sequence_diagram import build_sequence_diagram

from pathlib import Path

# Determine project root and assets directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"

# Initialize Dash
app = Dash(
    __name__,
    assets_folder=str(ASSETS_DIR)
)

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

CURRENT_LOG_STYLE = {
    "backgroundColor": "#E8EDF5",
    "color": "#172B4D",
    "padding": "12px 16px",
    "marginTop": "16px",
    "marginBottom": "16px",
    "borderRadius": "8px",
    "border": "1px solid #CDD5E0",
    "fontSize": "16px",
    "fontWeight": "bold",
}


def format_log_label(filename, records):
    """Construct a descriptive label for a recorded session."""
    application_label = get_application_label(records)
    description = get_log_description(records)

    display_text = filename

    if application_label:
        display_text += f" — {application_label}"

    if description:
        display_text += f" — {description}"

    return display_text


def serve_layout():
    """
    Construct and return the Dash application layout for Smart Card Explorer.

    This function is assigned to app.layout as a callable rather than
    as a static layout. This allows the list of available log files
    to be refreshed when the application layout is requested.

    The function performs the following operations:

        1. Discover available JSONL log files.
        2. Retrieve application labels and optional user-defined
           descriptions from each log.
        3. Construct the log selection dropdown options.
        4. Select the most recent log as the default recording.
        5. Construct the application header and illustration.
        6. Define the application's five primary tabs:

            Sequence Diagram:
                Displays a dynamically generated graphical
                representation of card activation, APDU commands,
                and their corresponding responses using Plotly.

           Communication:
               Displays the sequence of APDU commands and responses
               exchanged between the terminal and the card, together
               with interpretations of the recorded data.

           Card Data:
               Displays selected information extracted from the
               payment application.

           Reader:
               Displays information about the smart card reader,
               card detection, ATR, and recording session.

           Logs:
               Provides log file selection and a tabular display
               of the recorded JSONL data.

    Dynamic content within the tabs is populated by Dash callbacks
    when a log file or communication workflow step is selected.

    Returns:
        html.Div: The top-level Dash component containing the
                  complete application layout.
    """
    # --------------------------------------------------
    # Discover available log files
    # --------------------------------------------------
    # Retrieve the chronologically sorted list of JSONL
    # recordings available in the logs directory.
    log_files = list_logs()

    # --------------------------------------------------
    # Construct log selection options
    # --------------------------------------------------
    # Augment each filename with the payment application
    # label returned by the card and the optional metadata
    # description supplied by the user.
    #
    # The dropdown label contains the descriptive text,
    # while its underlying value remains the original
    # filename used to retrieve the recording.
    log_filenames_aug = []

    for filename in log_files:
        records = read_log(filename)

        log_filenames_aug.append({
            "label": format_log_label(filename, records),
            "value": filename,
        })

    # --------------------------------------------------
    # Select the default recording
    # --------------------------------------------------
    # Because list_logs() returns filenames in sorted order,
    # the last entry represents the most recent recording.
    # If no recordings exist, leave the selection unset.

    selected_log = None

    if log_files:
        selected_log = log_files[-1]

    # --------------------------------------------------
    # Construct the application layout
    # --------------------------------------------------
    # The top-level Div contains the application header,
    # communication illustration, and tabbed interface.
    #
    # Components with assigned IDs provide the interface
    # between the application layout and Dash callbacks.

    return html.Div([
        # --------------------------------------------------
        # Application header and illustration
        # --------------------------------------------------
        html.H1("Smart Card Explorer",style=HEADER_STYLE),

        html.H2("Smart-Card Explorer — Contactless or Contact",style={"textAlign": "center"}),

        html.Img(
            src=app.get_asset_url("card-terminal-interaction.svg"),
            style={"width": "100%", "maxWidth": "1200px"},
            alt="Commands and responses between a card and simulated terminal",),

        # --------------------------------------------------
        # Primary application navigation
        # --------------------------------------------------
        # The Logs tab is displayed initially.
        # Tab appearance is controlled by the style
        # definitions established earlier in this module.
        dcc.Tabs(id="main-tabs",value="logs",
            children=[
                # --------------------------------------------------
                # Logs tab
                # --------------------------------------------------
                # Allow the user to select a recorded interaction
                # and examine its individual JSONL records.
                #
                # Changing the selected log triggers a callback
                # that updates the log table, communication
                # workflow, card data, and reader information.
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
                        # ------------------------------------------
                        # Recorded communication table
                        # ------------------------------------------
                        # Display individual log records, including
                        # timestamps, record types, data, and APDU
                        # status words.
                        #
                        # Conditional formatting visually
                        # distinguishes commands, responses,
                        # errors, warnings, and successful status
                        # words.
                        #
                        # Table contents are supplied dynamically
                        # by the load_session() callback.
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
                ),
                # --------------------------------------------------
                # Sequence Diagram tab
                # --------------------------------------------------
                # Display a graphical representation of the recorded
                # interaction between the card reader and smart card.
                #
                # The Plotly figure is constructed by
                # build_sequence_diagram() in sequence_diagram.py.
                #
                # Changing the selected log triggers the
                # show_sequence_diagram() callback.

                dcc.Tab(
                    label="Sequence Diagram",
                    value="sequence-diagram",
                    style=TAB_STYLE,
                    selected_style=SELECTED_TAB_STYLE,
                    children=[
                        html.Div(
                            id="sequence-diagram-details"
                        ),
                    ],
                ),
                # --------------------------------------------------
                # Communication tab
                # --------------------------------------------------
                # Present the recorded communication workflow
                # between the terminal and the smart card.
                #
                # workflow-data:
                #     Stores the reconstructed communication steps.
                #
                # workflow-selector:
                #     Allows the user to select an individual step.
                #
                # exchange-details:
                #     Displays the selected command, response,
                #     status words, and decoded interpretation.
                dcc.Tab(
                    label="Communication",
                    value="communication",
                    style=TAB_STYLE,
                    selected_style=SELECTED_TAB_STYLE,
                    children=[
                        dcc.Store(id="workflow-data", data=[]),

                        # Identify the recording being examined.
                        html.Div(
                            id="workflow-session",
                            style=CURRENT_LOG_STYLE,
                        ),

                        html.Div([
                            html.Aside([
                                html.H3("Communication Workflow"),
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
                # --------------------------------------------------
                # Card Data tab
                # --------------------------------------------------
                # Present selected payment application data
                # extracted from the recorded card responses.
                #
                # The card-data-details component is populated
                # dynamically by the load_session() callback.
                dcc.Tab(
                    label="Card Data",
                    value="card-data",
                    style=TAB_STYLE,
                    selected_style=SELECTED_TAB_STYLE,
                    children=[
                        html.Div(id="card-data-details"),
                    ],
                ),
                # --------------------------------------------------
                # Reader tab
                # --------------------------------------------------
                # Present information about the selected reader,
                # available readers, card detection, ATR, and
                # recording session timestamps.
                #
                # The reader-details component is populated
                # dynamically by the load_session() callback.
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
            ]
        )
    ], style=CONTENT_STYLE)

# --------------------------------------------------
# Register the application layout
# --------------------------------------------------
# Assign the function itself rather than its return value.
# Dash invokes serve_layout() when constructing the layout,
# allowing newly created log files to become available
# without restarting the application server.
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
    fields = decode_ppse_command(exchange)

    content = [
        html.P(
            "The terminal selects the Proximity Payment System Environment (PPSE) "
            "to discover the payment applications available for contactless use."
        ),
        html.H5("Decoded command sent to card"),
        decoded_table(
            ("Field", "Value", "Meaning"),
            fields,
            widths=("10%", "35%", "55%")
        ),
        html.H5("Response from the card"),
    ]

    if not successful_response(exchange):
        content.append(html.P(
            "The card did not report successful completion of SELECT PPSE."
        ))
        return content

    applications = decode_ppse_response(exchange)
    content.append(html.P(
        f"SELECT PPSE completed successfully. "
        f"The response contains {len(applications)} payment application entries."
    ))
    for application in applications:
        fields = [
            html.Li("Application label — " + application["label"]),
            html.Li("Application identifier (AID) — " + application["aid"]),
        ]
        if application["priority"] is not None:
            fields.append(html.Li(f"Selection priority — {application['priority']}"))
        content.append(html.Ul(fields))
    content.append(html.P(
        "The terminal uses these application entries to choose an application "
        "it supports. The next SELECT AID exchange selects that application."
    ))
    return content


def decoded_table(headers, rows, widths=None):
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
    # Apply optional column widths.
    if widths is not None:
        for index, width in enumerate(widths):
            column_styles[index].update({
                "width": width,
                "minWidth": "0",
                "whiteSpace": "normal",
                "overflowWrap": "anywhere",
            })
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
       ], style={
        "width": "100%",
        "borderCollapse": "collapse",
        "tableLayout": "fixed" if widths is not None else "auto",
    })


def command_fields(exchange):
    data, rows = decode_command_fields(exchange)

    return data, decoded_table(
        ("Field", "Value", "Meaning"),
        rows,
        widths=("10%", "35%", "55%")
    )


def describe_select_aid(exchange):
    aid, command_table = command_fields(exchange)
    content = [
        html.P(
            "The terminal selects a payment application using its application "
            "identifier (AID). The card returns information about that application "
            "and the terminal data it needs to begin processing."
        ),
        html.H5("Decoded command sent to card"),
        command_table,
        html.H5("Selected application"),
    ]
    if not successful_response(exchange):
        content.append(html.P(
            "The card did not report successful application selection."
        ))
        return content

    rows, pdol = decode_select_aid_response(exchange, aid)
    content.append(decoded_table(("Field", "Recorded value"), rows))

    pdol_rows, total_length = describe_dol(pdol)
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
                pdol_rows,
            ),
            html.P(f"Total requested data length: {total_length} bytes."),
        ])
    else:
        content.append(html.P(
            "No PDOL fields were requested. The terminal can send an empty "
            "PDOL command template (83 00) in GET PROCESSING OPTIONS."
        ))
    return content


def display_flags(flags, uppercase=False):
    """Render decoded Boolean flags as a list."""
    yes, no = ("Yes", "No") if uppercase else ("yes", "no")
    return html.Ul([
        html.Li(f"{description}: {yes if enabled else no}")
        for description, enabled in flags.items()
    ])


def describe_gpo(exchange, selection):
    command_data, command_table = command_fields(exchange)
    content = [
        html.P(
            "GET PROCESSING OPTIONS starts processing for the selected application. "
            "The terminal supplies the data requested by the card's PDOL. "
            "The response describes how processing should proceed."
        ),
        html.H5("Decoded command sent to card"),
        command_table,
        html.H5("Terminal values sent — command template 83"),
    ]
    command = decode_gpo_command(command_data, selection)
    content.append(html.P(command["message"]))
    if command["fields"]:
        content.append(decoded_table(
            ("Tag", "Field", "Bytes", "Recorded hex", "Meaning"),
            [(*row[:-1], html.Div([display_flags(row[-1], uppercase=True)])
              if isinstance(row[-1], dict) else row[-1])
             for row in command["fields"]],
        ))
    elif command.get("matched"):
        content.append(html.P("The terminal sent an empty PDOL value."))

    content.append(html.H5("Response from the card"))
    if not successful_response(exchange):
        content.append(html.P(
            "The card did not report successful completion of GET PROCESSING OPTIONS."
        ))
        return content

    response = decode_gpo_response(exchange, command["visa"])
    if response["template"] == 0x80:
        content.append(html.P(
            "Response template 80 contains the two-byte AIP followed by the AFL."
        ))
    else:
        content.append(html.P(
            "Response template 77 contains individually tagged card data."
        ))
    rows = [(*row[:-1], display_flags(row[-1]) if isinstance(row[-1], dict) else row[-1])
            for row in response["rows"]]
    content.append(decoded_table(("Tag", "Field", "Recorded hex", "Meaning"), rows))
    if response["online_authorization_requested"]:
        content.append(html.P(
            "This response requests online authorization. Issuer authorization "
            "would be a later step in a merchant transaction."
        ))

    content.append(html.H5("Application records — AFL"))
    if response["afl"]:
        content.append(decoded_table(
            ("Short file identifier", "First record", "Last record",
             "Records for offline authentication"),
            response["afl"],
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


def describe_read_record(exchange, preceding_steps):
    """Present the READ RECORD command and returned application data."""

    command = decode_read_record_command(exchange)

    sfi = command["sfi"]
    record_number = command["record_number"]

    content = [
        html.P(
            f"The terminal requests record {record_number} "
            f"from application file SFI {sfi}."
        ),
        html.H5("Decoded command sent to card"),
        decoded_table(
            ("Field", "Value", "Meaning"),
            command["rows"],
            widths=("10%", "35%", "55%"),
        ),
    ]

    # Locate the preceding GET PROCESSING OPTIONS exchange.
    for step in reversed(preceding_steps):

        if step.get("kind") != "exchange":
            continue

        previous = step["exchange"]

        if previous["name"] == "SELECT AID":
            break

        if previous["name"] == "GET PROCESSING OPTIONS":

            if successful_response(previous):

                gpo = decode_gpo_response(previous, visa=False)

                for file_id, first, last, offline in gpo["afl"]:

                    if file_id == sfi and first <= record_number <= last:

                        content.append(html.P(
                            f"The Application File Locator (AFL) "
                            f"returned during GET PROCESSING OPTIONS "
                            f"identifies records {first} through {last} "
                            f"in application file SFI {sfi}."
                        ))

                        if record_number < first + offline:
                            content.append(html.P(
                                "This record is identified for "
                                "offline data authentication."
                            ))

                        break

            break

    content.append(html.H5("Response from the card"))

    if not successful_response(exchange):
        content.append(html.P(
            "The card did not report successful completion "
            "of READ RECORD."
        ))
        return content

    content.append(html.P(
        "Response template 70 contains the requested "
        "application record and its associated data elements."
    ))

    rows = decode_read_record_response(exchange)

    content.append(decoded_table(
        ("Tag", "Field", "Bytes", "Recorded hex", "Meaning"),
        rows,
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
            selection = preceding_selection(preceding_steps)
            return describe_gpo(exchange, selection)

        if exchange["name"].startswith("READ RECORD"):
            return describe_read_record(exchange, preceding_steps)

    except (ValueError, IndexError, TypeError) as error:
        return html.P(
            f"These recorded fields could not be decoded: {error}"
        )

    return []


def reader_details(records, filename):
    """Present reader information from the selected recording."""
    readers, selected, atr_values, detected, started, completed = extract_reader_details(records)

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
    """Present extracted card data without interpreting raw TLV bytes."""
    try:
        card = extract_card_data(steps)
    except (ValueError, IndexError) as exc:
        return html.P(f"Cannot decode card data: {exc}")
    if card is not None:
        return html.Div([
            html.H3("Card Data"),
            html.P(f"Source: {card['source']} — tag 57"),
            decoded_table(("Field", "Value"), card["rows"]),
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
        format_log_label(filename, records),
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

# --------------------------------------------------
# Sequence diagram callback
# --------------------------------------------------
# Generate a Plotly sequence diagram whenever the user
# selects a different JSONL log.
#
# All log processing and graphical construction are
# performed within sequence_diagram.py.

@callback(
    Output("sequence-diagram-details", "children"),
    Input("log-selector", "value"),
)
def show_sequence_diagram(filename):
    """Display the sequence diagram for the selected log."""

    if not filename:
        return html.P(
            "Select a recording in Logs to view its sequence diagram."
        )

    records = read_log(filename)

    fig = build_sequence_diagram(filename)

    return html.Div([
        html.Div(
            format_log_label(filename, records),
            style=CURRENT_LOG_STYLE
        ),
        dcc.Graph(figure=fig)
    ])

if __name__ == "__main__":
    app.run(debug=True)

