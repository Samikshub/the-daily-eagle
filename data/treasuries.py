import pandas as pd
import streamlit as st
import requests
from io import BytesIO

from config.assets import TREASURIES


@st.cache_data(ttl=900, show_spinner=False)
def get_treasury_data():
    series_ids = list(TREASURIES.values())
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv"

    try:
        response = requests.get(
            url,
            params={"id": ",".join(series_ids)},
            timeout=(4, 12),
        )
        response.raise_for_status()
        data = pd.read_csv(BytesIO(response.content))
        data = data.sort_values("observation_date")
        results = []

        for maturity, series in TREASURIES.items():
            if series not in data.columns:
                raise ValueError(f"FRED response is missing {series}.")

            observations = pd.to_numeric(data[series], errors="coerce").dropna()
            if observations.empty:
                results.append({
                    "maturity": maturity,
                    "yield": None,
                    "change_bp": None,
                    "series": series,
                    "source": "FRED / Federal Reserve",
                    "date": None,
                    "error": f"No observations returned for {series}."
                })
                continue

            latest = float(observations.iloc[-1])
            previous = float(observations.iloc[-2]) if len(observations) >= 2 else None
            change = (latest - previous) * 100 if previous is not None else None
            observation_date = data.loc[observations.index[-1], "observation_date"]

            results.append({
                "maturity": maturity,
                "yield": latest,
                "change_bp": change,
                "series": series,
                "source": "FRED / Federal Reserve",
                "date": observation_date
            })

    except Exception as exc:
        results = [
            {
                "maturity": maturity,
                "yield": None,
                "change_bp": None,
                "series": series,
                "source": "FRED / Federal Reserve",
                "date": None,
                "error": str(exc)
            }
            for maturity, series in TREASURIES.items()
        ]

    result = pd.DataFrame(results)
    maturity_order = list(TREASURIES)
    result["maturity"] = pd.Categorical(
        result["maturity"], categories=maturity_order, ordered=True
    )
    return result.sort_values("maturity").reset_index(drop=True)
