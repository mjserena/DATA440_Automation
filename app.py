
from dash import Dash, html, dcc

app = Dash(__name__)

app.title = "Smart-Card Explorer"

app.layout = html.Div([

    html.H2(
        "Smart-Card Explorer — Contactless",
        style={"textAlign": "center"}
    ),

    dcc.Tabs(
        id="main-tabs",
        value="communication",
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
                value="logs"
            )
        ]
    )

])

if __name__ == "__main__":
    app.run(debug=True)
