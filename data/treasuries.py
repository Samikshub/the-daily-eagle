import pandas as pd
import streamlit as st
import requests
from datetime import date, timedelta
from io import BytesIO

from config.assets import TREASURIES


@st.cache_data(ttl=900, show_spinner=False)
def get_treasury_data():
    start_date = (date.today() - timedelta(days=30)).isoformat()
    results = []

    # Keep requests sequential. FRED returned unreliable results when these
    # series were fetched concurrently; the shorter date range keeps payloads
    # small while preserving the reliable per-series endpoint.
    with requests.Session() as session:
        for maturity, series in TREASURIES.items():
            try:
                response = session.get(
                    "https://fred.stlouisfed.org/graph/fredgraph.csv",
                    params={"id": series, "cosd": start_date},
                    timeout=30,
                )
                response.raise_for_status()
                data = pd.read_csv(BytesIO(response.content))
                data[series] = pd.to_numeric(data[series], errors="coerce")
                data = data.dropna(subset=[series]).sort_values("observation_date")

                latest = float(data[series].iloc[-1])
                previous = float(data[series].iloc[-2]) if len(data) >= 2 else None
                change = (latest - previous) * 100 if previous is not None else None

                results.append({
                    "maturity": maturity,
                    "yield": latest,
                    "change_bp": change,
                    "series": series,
                    "source": "FRED / Federal Reserve",
                    "date": data["observation_date"].iloc[-1]
                })

            except Exception as exc:
                results.append({
                    "maturity": maturity,
                    "yield": None,
                    "change_bp": None,
                    "series": series,
                    "source": "FRED / Federal Reserve",
                    "date": None,
                    "error": str(exc)
                })

    result = pd.DataFrame(results)
    maturity_order = list(TREASURIES)
    result["maturity"] = pd.Categorical(
        result["maturity"], categories=maturity_order, ordered=True
    )
    return result.sort_values("maturity").reset_index(drop=True)
