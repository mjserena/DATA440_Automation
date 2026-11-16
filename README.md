# DATA 440: Automation & Workflows

Coursework and projects for DATA440-14-F26 at William & Mary.

## Environment

This repository uses `uv` for Python package and environment management.

To install/synchronize the environment:

    uv sync

To launch JupyterLab:

    uv run jupyter lab

## Dependencies

- Python 3.12
- pandas
- NumPy
- Matplotlib
- JupyterLab

# Smart-Card Explorer

## Overview

Smart-Card Explorer is a Python application developed as part of the DATA 440 Automation and Workflow final project at William & Mary.

The application uses `pyscard` to communicate with smart-card readers and payment cards. A graphical user interface, developed using Dash and Plotly, will allow users to visualize the communication sequence, examine individual APDU exchanges, and explore decoded card data.

## Repository Structure

```text
DATA440_Automation/
│
├── app.py
├── pyproject.toml
├── uv.lock
├── README.md
├── notebooks/
│   └── Smart_Card_Explorer.ipynb
└── src/
    ├── __init__.py
    ├── card_reader.py
    ├── tlv_decoder.py
    └── visualization.py
```

## File Descriptions

| File | Responsibility |
|---|---|
| `app.py` | Creates the Dash interface, including tabs, buttons, panels, and callbacks. Serves as the application entry point. |
| `src/card_reader.py` | Contains `pyscard` code for connecting to smart-card readers, selecting applications, and exchanging APDU commands and responses. |
| `src/tlv_decoder.py` | Contains functions for parsing and decoding Tag-Length-Value (TLV) data returned by the card. |
| `src/visualization.py` | Uses Plotly to create graphical representations of the communication sequence between the reader and card. |
| `notebooks/Smart_Card_Explorer.ipynb` | Development and testing notebook containing the original smart-card communication code. |
| `pyproject.toml` | Defines the project's Python requirements and dependencies managed by UV. |
| `uv.lock` | Records resolved dependencies to support reproducible installations. |
| `README.md` | Provides project documentation, setup instructions, and an overview of the application. |

## Application Architecture

The application separates smart-card communication from the graphical user interface.

1. **Dash Interface:** Provides controls for initiating card operations and examining their results.
2. **Card Reader Module:** Communicates with the physical smart-card reader using `pyscard`.
3. **TLV Decoder:** Interprets structured data returned by the card.
4. **Plotly Visualization:** Displays the communication sequence and allows users to examine individual exchanges.

The Jupyter notebook remains available for independent testing and development.

## Running the Application

From the repository's root directory:

```bash
uv sync
uv run python app.py
```

Once the Dash server starts, open the application in a browser:

`http://127.0.0.1:8050`


