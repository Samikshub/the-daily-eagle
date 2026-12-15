import pandas as pd
import streamlit as st
import requests
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor, as_completed

from config.assets import TREASURIES


@st.cache_data(ttl=900, show_spinner=False)
def get_treasury_data():
    def fetch_one(maturity, series):
        try:
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
            response = requests.get(url, timeout=8)
            response.raise_for_status()
            data = pd.read_csv(BytesIO(response.content))

            # Remove missing observations
            data = data[data[series] != "."]

            latest = float(data[series].iloc[-1])

            if len(data) >= 2:
                previous = float(data[series].iloc[-2])
                change = (latest - previous) * 100
            else:
                change = None

            return {
                "maturity": maturity,
                "yield": latest,
                "change_bp": change,
                "series": series,
                "source": "FRED / Federal Reserve",
                "date": data["observation_date"].iloc[-1]
            }

        except Exception as e:

            return {
                "maturity": maturity,
                "yield": None,
                "change_bp": None,
                "series": series,
                "source": "FRED / Federal Reserve",
                "date": None,
                "error": str(e)
            }

    results = []
    with ThreadPoolExecutor(max_workers=len(TREASURIES)) as executor:
        futures = [executor.submit(fetch_one, m, s) for m, s in TREASURIES.items()]
        for future in as_completed(futures):
            results.append(future.result())
    return pd.DataFrame(results)
