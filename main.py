"""
Smart Card Communication Explorer

This application provides a graphical interface for examining
and interpreting EMV contactless card communications.

The application reads previously recorded APDU command and
response logs, decodes EMV data elements, and presents the
transaction sequence in a human-readable format.

Developed as part of DATA 440 - Automation and Workflow
at William & Mary.

Usage:
    uv run python main.py
"""

__author__ = "Mark Serena"

from src.app import app

def main():
    app.run(debug=True)

if __name__ == "__main__":
    main()
