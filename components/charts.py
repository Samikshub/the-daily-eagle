import plotly.graph_objects as go
import pandas as pd


def create_yield_curve(treasury_data):

    maturities = [
        "2Y",
        "3Y",
        "5Y",
        "7Y",
        "10Y",
        "20Y",
        "30Y"
    ]

    curve_data = treasury_data[
        treasury_data["maturity"].isin(maturities)
    ].copy()
    curve_data["yield"] = pd.to_numeric(curve_data["yield"], errors="coerce")
    curve_data = curve_data.dropna(subset=["yield"])

    curve_data["maturity"] = pd.Categorical(
        curve_data["maturity"],
        categories=maturities,
        ordered=True
    )

    curve_data = curve_data.sort_values("maturity")

    if curve_data.empty:
        fig = go.Figure()
        fig.update_layout(
            title=dict(
                text="US Treasury Yield Curve",
                font=dict(color="#111111", family="Google Sans Flex, sans-serif"),
            ),
            height=450,
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
            font=dict(color="#111111", family="Google Sans Flex, sans-serif"),
            xaxis=dict(title=dict(text="Maturity", font=dict(color="#111111"))),
            yaxis=dict(title=dict(text="Yield (%)", font=dict(color="#111111"))),
            annotations=[dict(text="Treasury yield data is temporarily unavailable", showarrow=False, font=dict(color="#444444"))],
        )
        return fig

    # Dynamic Y-axis range
    min_yield = curve_data["yield"].min()
    max_yield = curve_data["yield"].max()

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=curve_data["maturity"].str.replace(
                "Y", ""
            ).astype(int),

            y=curve_data["yield"],

            mode="lines+markers",

            name="Treasury Yield",

            line=dict(
                color="#555555",
                width=2
            ),

            marker=dict(
                color="#555555",
                size=7
            )
        )
    )

    fig.update_layout(
        title=dict(
            text="US Treasury Yield Curve",
            font=dict(color="#111111", family="Google Sans Flex, sans-serif"),
        ),

        height=450,

        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",

        font=dict(
            color="#111111",
            family="Google Sans Flex, sans-serif"
        ),

        xaxis=dict(
            title=dict(text="Maturity", font=dict(color="#111111")),
            tickfont=dict(color="#333333"),

            tickmode="array",

            tickvals=[
                2,
                3,
                5,
                7,
                10,
                20,
                30
            ],

            ticktext=[
                "2Y",
                "3Y",
                "5Y",
                "7Y",
                "10Y",
                "20Y",
                "30Y"
            ],

            gridcolor="#D8D8D8",

            zerolinecolor="#D8D8D8"
        ),

        yaxis=dict(
            title=dict(text="Yield (%)", font=dict(color="#111111")),
            tickfont=dict(color="#333333"),

            gridcolor="#D8D8D8",

            zerolinecolor="#D8D8D8",

            tickformat=".1f",

            range=[
                min_yield - 0.1,
                max_yield + 0.1
            ]
        ),

        hovermode="x unified"
    )

    return fig
