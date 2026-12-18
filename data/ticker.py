import yfinance as yf
import pandas as pd
import streamlit as st

from config.assets import SECTOR_ETFS


@st.cache_data(ttl=600, show_spinner=False)
def get_sector_etf_ticker_data():
    try:
        tickers = list(SECTOR_ETFS.values())
        prices = yf.download(
            tickers=tickers,
            period="5d",
            interval="1d",
            group_by="ticker",
            auto_adjust=False,
            threads=True,
            progress=False,
            timeout=8,
        )
        results = []
        for sector, ticker in SECTOR_ETFS.items():
            try:
                close = prices[ticker]["Close"].dropna()
                if close.empty:
                    continue
                price = float(close.iloc[-1])
                previous = float(close.iloc[-2]) if len(close) > 1 else None
                change = ((price / previous) - 1) * 100 if previous else None
                results.append({
                    "sector": sector,
                    "ticker": ticker,
                    "price": price,
                    "change_pct": change,
                })
            except (KeyError, TypeError, ValueError):
                continue
        return pd.DataFrame(results)
    except Exception:
        return pd.DataFrame(columns=["sector", "ticker", "price", "change_pct"])
