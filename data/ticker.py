import yfinance as yf
import pandas as pd
import streamlit as st

from config.assets import SP100


@st.cache_data(ttl=600, show_spinner=False)
def get_sp100_ticker_data():
    try:
        prices = yf.download(
            tickers=SP100,
            period="5d",
            interval="1d",
            group_by="ticker",
            auto_adjust=False,
            threads=True,
            progress=False,
            timeout=8,
        )
        results = []
        for ticker in SP100:
            try:
                close = prices[ticker]["Close"].dropna()
                if close.empty:
                    continue
                price = float(close.iloc[-1])
                previous = float(close.iloc[-2]) if len(close) > 1 else None
                change = ((price / previous) - 1) * 100 if previous else None
                results.append({"ticker": ticker, "price": price, "change_pct": change})
            except (KeyError, TypeError, ValueError):
                continue
        return pd.DataFrame(results)
    except Exception:
        return pd.DataFrame(columns=["ticker", "price", "change_pct"])
