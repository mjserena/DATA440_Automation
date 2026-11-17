
from dash import Dash, html, dcc, dash_table
from dash import Input, Output, callback

from src.log_reader import list_logs, read_log


# Initialize Dash
app = Dash(__name__)
app.title = "Smart-Card Explorer"


# Get available log files
log_files = list_logs()

# Initially select the most recent log file
selected_log = None

if log_files:
    selected_log = log_files[-1]


# Define application layout
app.layout = html.Div([

    html.H2(
        "Smart-Card Explorer — Contactless",
        style={"textAlign": "center"}
    ),

    dcc.Tabs(
        id="main-tabs",
        value="logs",
        children=[

            dcc.Tab(
                label="Communication",
                value="communication"
            ),

            dcc.Tab(
                label="Card Data",
                value="card-data"
            ),

            dcc.Tab(
                label="Reader",
                value="reader"
            ),

            dcc.Tab(
                label="Logs",
                value="logs",
                children=[

                    html.H3("Card Reader Log"),

                    html.Label("Log File"),

                    dcc.Dropdown(
                        id="log-selector",
                        options=log_files,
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
                            "height": "auto"
                        },

                        style_header={
                            "fontWeight": "bold"
                        },

                        page_size=15
                    )
                ]
            )
        ]
    )
])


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


# Update the table when a log file is selected
@callback(
    Output("log-table", "data"),
    Input("log-selector", "value")
)
def update_log_table(filename):

    rows = []

    if filename:
        records = read_log(filename)
        rows = format_records(records)

    return rows


if __name__ == "__main__":
    app.run(debug=True)

