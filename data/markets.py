import yfinance as yf
import pandas as pd
import streamlit as st


@st.cache_data(ttl=300, show_spinner=False)
def get_market_data(instruments):

    results = []
    tickers = list(instruments.values())

    try:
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
    except Exception as exc:
        prices = pd.DataFrame()
        download_error = str(exc)
    else:
        download_error = "No market data returned by Yahoo Finance."

    for name, ticker in instruments.items():
        try:
            if prices.empty:
                raise ValueError(download_error)

            if isinstance(prices.columns, pd.MultiIndex):
                ticker_prices = prices[ticker]
            else:
                ticker_prices = prices

            close = ticker_prices["Close"].dropna()
            if close.empty:
                raise ValueError("No closing prices returned for this ticker.")

            latest = close.iloc[-1]
            previous = close.iloc[-2] if len(close) >= 2 else None
            change_pct = ((latest / previous) - 1) * 100 if previous else None

            results.append({
                "name": name,
                "ticker": ticker,
                "value": latest,
                "change_pct": change_pct,
                "source": "Yahoo Finance",
                "timestamp": close.index[-1]
            })

        except Exception as exc:
            results.append({
                "name": name,
                "ticker": ticker,
                "value": None,
                "change_pct": None,
                "source": "Yahoo Finance",
                "timestamp": None,
                "error": str(exc)
            })

    return pd.DataFrame(results)
