# --------------------------------------------------
# Import libraries and project modules
# --------------------------------------------------
import plotly.graph_objects as go

from src.log_reader import (
    read_log,
    build_exchanges,
    build_workflow,
)

from src.decoder import decode_read_record_command

def build_sequence_diagram(filename):
    """
    Generate a Plotly sequence diagram representing the
    communication between a card reader and a smart card.

    Parameters
    ----------
    filename : str
        Name of the JSONL log containing the recorded
        card interaction.

    Returns
    -------
    plotly.graph_objects.Figure
        Sequence diagram representing card activation,
        APDU commands and their corresponding responses.
    """

    # Read and process the selected JSONL log.
    records = read_log(filename)
    exchanges = build_exchanges(records)
    steps = build_workflow(records)


    # --------------------------------------------------
    # Initialize Plotly figure
    # --------------------------------------------------
    fig = go.Figure()

    command_color = "blue"
    response_color = "green"
    error_color = "red"

    # --------------------------------------------------
    # Calculate diagram dimensions and spacing
    # --------------------------------------------------
    reader_x = 1
    card_x = 5
    center_x = 3

    arrow_spacing = 1
    exchange_spacing = 1.5
    label_offset = 0.5

    # Determine how many events are in this particular log
    # Need this to later determine figure height
    exchange_count = len(exchanges)

    event_spacing = 2.5

    # Calculate the vertical length of the participant lifelines
    # based on the number of recorded APDU exchanges.
    #
    # Each exchange consists of a command and response arrow.
    # Additional spacing visually separates successive exchanges.
    #
    # Calculating the length dynamically allows the diagram to
    # accommodate logs containing varying numbers of exchanges.

    lifeline_length = (
        exchange_count * (arrow_spacing + exchange_spacing)
        + event_spacing
    )

    y_position = lifeline_length

    # --------------------------------------------------
    # Draw participant lifelines
    # --------------------------------------------------

    # Card reader lifeline
    fig.add_shape(
        type="line",
        x0=reader_x,
        y0=0,
        x1=reader_x,
        y1=lifeline_length + 1,
        line=dict(color="gray", width=2, dash="dash")
    )

    # Payment card lifeline
    fig.add_shape(
        type="line",
        x0=card_x,
        y0=0,
        x1=card_x,
        y1=lifeline_length + 1,
        line=dict(color="gray", width=2, dash="dash")
    )

    # Participant names
    fig.add_annotation(
        x=reader_x,
        y=lifeline_length + 1.5,
        text="Card Reader",
        showarrow=False,
        font=dict(size=16, color="black")
    )

    fig.add_annotation(
        x=card_x,
        y=lifeline_length + 1.5,
        text="Payment Card",
        showarrow=False,
        font=dict(size=16, color="black")
    )

    # --------------------------------------------------
    # Draw card detection and ATR events
    # --------------------------------------------------
    for step in steps:

        if step["kind"] == "event":

            if "atr" in step:

                atr = step["atr"]

                # Card detection label
                fig.add_annotation(
                    x=center_x,
                    y=y_position + label_offset,
                    text="Card Detected",
                    showarrow=False,
                    font=dict(size=14, color="purple")
                )

                y_position -= arrow_spacing

                # ATR arrow
                fig.add_annotation(
                    x=reader_x,
                    y=y_position,
                    ax=card_x,
                    ay=y_position,
                    xref="x",
                    yref="y",
                    axref="x",
                    ayref="y",
                    showarrow=True,
                    arrowhead=2,
                    arrowwidth=2,
                    arrowcolor="purple"
                )

                # ATR label
                fig.add_annotation(
                    x=center_x,
                    y=y_position + label_offset,
                    text="ATR Reported",
                    showarrow=False,
                    font=dict(size=14, color="purple")
                )

                y_position -= exchange_spacing

                break

    # --------------------------------------------------
    # Draw APDU command and response exchanges
    # --------------------------------------------------
    for exchange_number, exchange in enumerate(exchanges, start=1):

        command_name = f"{exchange_number}. {exchange['name']}"
        if exchange["name"] == "READ RECORD":

            record_details = decode_read_record_command(exchange)

            sfi = record_details["sfi"]
            record_number = record_details["record_number"]

            command_name += f" - SFI {sfi}, Record {record_number}"

        sw1 = int(exchange["sw1"], 16)
        sw2 = int(exchange["sw2"], 16)

        status = f"{sw1:02X} {sw2:02X}"

        if status == "90 00":
            response_text = status + " - Success"
            color = response_color
        else:
            response_text = status
            color = error_color

        # Draw command arrow
        fig.add_annotation(
            x=card_x,
            y=y_position,
            ax=reader_x,
            ay=y_position,
            xref="x",
            yref="y",
            axref="x",
            ayref="y",
            showarrow=True,
            arrowhead=2,
            arrowwidth=2,
            arrowcolor=command_color
        )

        # Label command
        fig.add_annotation(
            x=center_x,
            y=y_position + label_offset,
            text=command_name,
            showarrow=False,
            font=dict(size=14, color=command_color)
        )

        # Move down to the response
        y_position -= arrow_spacing

        # Draw response arrow
        fig.add_annotation(
            x=reader_x,
            y=y_position,
            ax=card_x,
            ay=y_position,
            xref="x",
            yref="y",
            axref="x",
            ayref="y",
            showarrow=True,
            arrowhead=2,
            arrowwidth=2,
            arrowcolor=color
        )

        # Label response
        fig.add_annotation(
            x=center_x,
            y=y_position + label_offset,
            text=response_text,
            showarrow=False,
            font=dict(size=14, color=color)
        )

        # Move down to the next command
        y_position -= exchange_spacing

    # --------------------------------------------------
    # Configure figure layout
    # --------------------------------------------------

    fig.update_xaxes(range=[0, 6], visible=False)
    fig.update_yaxes(range=[0, lifeline_length + 3], visible=False)

    figure_height = 380 + exchange_count * 180

    fig.update_layout(
        height=figure_height,
        plot_bgcolor="white",
        paper_bgcolor="white",
        margin=dict(t=20, b=20, l=40, r=40)
    )

    return fig

