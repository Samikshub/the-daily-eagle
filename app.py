import streamlit as st
import pandas as pd
from html import escape
import re

from datetime import datetime, time
from zoneinfo import ZoneInfo

from config.assets import INDICES
from data.markets import get_market_data
from data.treasuries import get_treasury_data
from data.commodities import get_commodity_data
from data.economic_calendar import get_economic_calendar
from data.news import get_news
from data.ticker import get_sector_etf_ticker_data
from components.charts import create_yield_curve


def get_scan_line(description, title="", max_chars=240):
    """Return a short, source-written first sentence for scanning a story."""
    text = re.sub(r"<[^<]+?>", " ", str(description or ""))
    text = re.sub(r"\s*\(Source:\s*[^)]*\)", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""

    first_sentence = re.split(
        r"(?<=[.!?])\s+(?=[A-Z0-9\"“])",
        text,
        maxsplit=1,
    )[0].strip()

    normalize = lambda value: re.sub(r"[^a-z0-9]+", "", str(value).lower())
    if not first_sentence or normalize(first_sentence) == normalize(title):
        return ""
    if len(first_sentence) > max_chars:
        first_sentence = first_sentence[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return first_sentence


def same_news_event(first_title, second_title):
    """Conservatively group headlines with strong word overlap."""
    stopwords = {
        "a", "an", "and", "are", "as", "at", "after", "amid", "before", "by", "for",
        "from", "in", "into", "is", "its", "of", "on", "over", "the", "to", "with",
        "market", "markets", "stock", "stocks", "share", "shares", "bond", "bonds",
        "investor", "investors", "says", "said", "show", "why", "what", "how",
    }

    def tokens(title):
        return {
            token for token in re.findall(r"[a-z0-9]+", str(title).lower())
            if len(token) > 2 and token not in stopwords
        }

    first = tokens(first_title)
    second = tokens(second_title)
    shared = len(first & second)
    return shared >= 2 and shared / min(len(first), len(second)) >= 0.65

# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="The Daily Eagle",
    page_icon="🦅",
    layout="wide",
    initial_sidebar_state="collapsed"
)


# =========================================================
# GLOBAL DESIGN SYSTEM
# =========================================================

st.markdown(
    """
    
<style>

@import url('https://fonts.googleapis.com/css2?family=Google+Sans+Flex:wght@400;500;600;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&display=swap');

:root {
    --tde-font: 'Google Sans Flex', sans-serif;
    --tde-editorial: 'DM Serif Display', Georgia, serif;
}

.tde-footer {
    margin-top: 4rem;
    padding-bottom: 2rem;
    text-align: center;
    font-family: var(--tde-font);
    font-size: 0.75rem;
    font-style: italic;
    color: var(--cream-muted);
    letter-spacing: 0.03em;
}

:root {
    --navy: #FFFFFF;
    --navy-light: #F4F4F4;
    --cream: #111111;
    --cream-muted: #5F5F5F;
    --gold: #555555;
    --gold-light: #222222;
    --border: #D8D8D8;
}


/* =====================================================
   GLOBAL PAGE
   ===================================================== */

.stApp {
    background-color: var(--navy);
    color: var(--cream);
}

.main {
    background-color: var(--navy);
}

html,
body,
[class*="css"] {
    font-family: var(--tde-font);

    color: var(--cream);
}

/* =====================================================
   HEADER MARKET STATUS
   ===================================================== */

.tde-header-row {
    display: flex;

    justify-content: space-between;

    align-items: flex-end;

    gap: 2rem;
}

.tde-market-status {
    text-align: right;

    padding-bottom: 0.15rem;
}

.tde-date {
    font-family:
        var(--tde-font);

    color:
        var(--cream);

    font-size: 1rem;

    margin-bottom: 0.35rem;
}

.market-open,
.market-closed {
    font-family:
        var(--tde-font);

    font-size: 0.75rem;

    font-weight: 700;

    letter-spacing: 0.1em;
}

.market-open {
    color:
        #16803C;
}

.market-closed {
    color:
        var(--gold);
}

.tde-market-description {
    font-family:
        var(--tde-font);

    color:
        var(--cream-muted);

    font-size: 0.68rem;

    margin-top: 0.25rem;
}


/* =====================================================
   SECTOR ETF TICKER
   ===================================================== */

.ticker-wrapper {
    width: 100vw !important;
    max-width: none !important;

    position: relative;
    left: 50%;

    transform: translateX(-50%);

    overflow: hidden;

    white-space: nowrap;

    border-top:
        1px solid var(--border);

    border-bottom:
        1px solid var(--border);

    background-color:
        var(--navy-light);

    margin-bottom: 2rem;

    padding:
        0.7rem 0;

    box-sizing: border-box;
}

.ticker-track {
    display: flex;

    width: max-content;

    animation:
        ticker-scroll 200s linear infinite;
}

.ticker-wrapper:hover .ticker-track {
    animation-play-state: paused;
}

.ticker-content {
    display: flex;

    align-items: center;

    flex-shrink: 0;

}

.ticker-item {
    display: inline-block;

    margin-right: 2.6rem;

    font-family:
        var(--tde-font);

    font-size: 0.75rem;

    color:
        var(--cream-muted);
}

.ticker-item strong {
    color:
        var(--cream);

    font-weight: 700;

    margin-right: 0.25rem;
}

.ticker-change {
    margin-left: 0.2rem;
    font-weight: 600;
}

.ticker-change.up {
    color: #16803C;
}

.ticker-change.down {
    color: #C62828;
}

.ticker-change.flat {
    color: var(--cream-muted);
}

@keyframes ticker-scroll {

    from {
        transform:
            translateX(0);
    }

    to {
        transform:
            translateX(-50%);
    }
}

# =========================================================
# US MARKET STATUS
# =========================================================

def get_us_market_status():

    eastern = ZoneInfo("America/New_York")

    now = datetime.now(eastern)

    current_time = now.time()

    market_open = time(
        9,
        30
    )

    market_close = time(
        16,
        0
    )

    premarket_start = time(
        4,
        0
    )

    afterhours_end = time(
        20,
        0
    )


    # Weekend

    if now.weekday() >= 5:

        return (
            "CLOSED",
            now,
            "Markets closed"
        )


    # Regular session

    if (
        market_open
        <= current_time
        < market_close
    ):

        return (
            "OPEN",
            now,
            "Regular session"
        )


    # Pre-market

    if (
        premarket_start
        <= current_time
        < market_open
    ):

        return (
            "PRE-MARKET",
            now,
            "Pre-market trading"
        )


    # After-hours

    if (
        market_close
        <= current_time
        < afterhours_end
    ):

        return (
            "AFTER HOURS",
            now,
            "After-hours trading"
        )


    return (
        "CLOSED",
        now,
        "Markets closed"
    )

/* =====================================================
   HEADINGS
   ===================================================== */

h1,
h2,
h3,
h4 {
    font-family:
        var(--tde-font);

    color: var(--cream);

    letter-spacing: -0.02em;
}

h1 {
    font-size: 3.7rem !important;
    line-height: 1.05 !important;
}

h2 {
    font-size: 2rem !important;
}

h3 {
    font-size: 1.35rem !important;
}


/* =====================================================
   TDE HEADER
   ===================================================== */

.tde-header {
    padding-top: 2.5rem;
    padding-bottom: 1.5rem;

    border-bottom:
        1px solid var(--border);

    margin-bottom: 2rem;
}

.tde-title {
    font-family: var(--tde-editorial);

    font-size: 4rem;
    font-weight: 700;

    line-height: 1;

    color: var(--cream);

    letter-spacing: -0.04em;
}

.tde-title span {
    color: var(--gold);
    font-style: italic;
}

.tde-subtitle {
    font-family:
        var(--tde-font);

    font-size: 1.15rem;
    font-style: italic;

    color: var(--cream-muted);

    margin-top: 1.1rem;
}


/* =====================================================
   SECTION HEADERS
   ===================================================== */

.section-header {
    display: flex;
    align-items: center;

    gap: 1rem;

    margin-top: 2.5rem;
    margin-bottom: 1rem;

    padding-bottom: 0.55rem;

    border-bottom:
        1px solid var(--border);
}

.section-header-title {
    font-family: var(--tde-editorial);

    font-size: 2rem;
    font-weight: 700;

    color: var(--cream);

    letter-spacing: -0.02em;
}

.section-header-accent {
    color: var(--gold);

    font-size: 0.8rem;
    font-weight: 700;

    text-transform: uppercase;

    letter-spacing: 0.12em;
}


/* =====================================================
   REGIONAL HEADERS
   ===================================================== */

.region-title {
    font-family:
        var(--tde-font);

    color: var(--cream);

    font-size: 1.4rem;
    font-weight: 600;

    margin-top: 1.3rem;
    margin-bottom: 0.8rem;

    padding-bottom: 0.3rem;

    border-bottom:
        1px solid var(--border);
}


/* =====================================================
   METRIC CARDS
   ===================================================== */

[data-testid="stMetric"] {
    background-color:
        var(--navy-light);

    border:
        1px solid var(--border);

    border-radius: 0;

    padding:
        1rem 1.1rem;
}

[data-testid="stMetricLabel"] {
    color:
        var(--cream-muted) !important;

    font-family:
        var(--tde-font);

    font-size: 0.82rem !important;

    text-transform: uppercase;

    letter-spacing: 0.07em;
}

[data-testid="stMetricValue"] {
    font-family: var(--tde-font);
    color: #202020 !important;

    font-size: 1.25rem !important;
}

[data-testid="stMetricValue"] * {
    color: #202020 !important;
}


/* =====================================================
   CAPTIONS
   ===================================================== */

.stCaption {
    color:
        var(--cream-muted) !important;
}


/* =====================================================
   DIVIDERS
   ===================================================== */

hr {
    border: none;

    border-top:
        1px solid var(--border);

    margin: 3rem 0;
    opacity: 0.8;
}


/* =====================================================
   ECONOMIC EVENTS
   ===================================================== */

.economic-event {

    padding:
        0.85rem 0 0.95rem 0;

    border-bottom:
        1px solid #dedede;

}

.economic-event-day {
    margin-top: 0.9rem;
    padding: 0.45rem 0;
    border-bottom: 1px solid #cfcfcf;
    color: #444444;
    font-family: var(--tde-font);
    font-size: 0.76rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
}

.economic-event-high {
    border-left: 3px solid #111111;
    padding-left: 0.75rem;
}


/* =====================================================
   EVENT HEADER
   ===================================================== */

.economic-event-top {

    display: grid;

    grid-template-columns:
        1.15fr 5.5fr 0.8fr;

    gap: 1.25rem;

    align-items: start;

}


/* =====================================================
   DATE / TIME
   ===================================================== */

.economic-event-date {

    font-family:
        var(--tde-font);

    font-size:
        0.68rem;

    font-weight:
        700;

    letter-spacing:
        0.08em;

    text-transform:
        uppercase;

    color:
        var(--cream);

}


.economic-event-date span {

    display: block;

    margin-top:
        0.25rem;

    font-size:
        0.74rem;

    font-weight:
        400;

    letter-spacing:
        0;

    text-transform:
        none;

    color:
        var(--cream-muted);

}


/* =====================================================
   EVENT NAME
   ===================================================== */

.economic-event-name {

    font-family:
        var(--tde-font);

    font-size:
        1.08rem;

    font-weight:
        600;

    line-height:
        1.2;

    color:
        var(--cream);

}

/* =====================================================
   ECONOMIC EVENT LINK
   ===================================================== */

.economic-event-link {
    color: #111111 !important;
    text-decoration: none;
    cursor: pointer;
    transition: color 0.2s ease;
}

.economic-event-link:hover {
    color: var(--gold-light);
    text-decoration: underline;
}

.economic-event-title {

    margin-top:
        0.2rem;

    font-family:
        var(--tde-font);

    font-size:
        0.74rem;

    line-height:
        1.35;

    font-weight:
        400;

    color: #4A4A4A;

}


/* =====================================================
   IMPACT
   ===================================================== */

.economic-event-impact {
    justify-self: end;
    display: inline-block;
    font-family:
        var(--tde-font);
    font-size:
        0.66rem;
    font-weight:
        700;
    letter-spacing:
        0.1em;
    padding: 0.2rem 0.5rem;
    border: 1px solid #cfcfcf;
    border-radius: 2px;
    color: #444444;
    background: #f4f4f4;
}

.economic-event-impact.impact-high {
    color: #ffffff;
    border-color: #111111;
    background: #111111;
}

.economic-event-impact.impact-low {
    color: #666666;
    background: #ffffff;
}


/* =====================================================
   CONSENSUS / PREVIOUS / ACTUAL
   ===================================================== */

.economic-event-details {

    display:
        grid;

    grid-template-columns:
        repeat(3, 1fr);

    gap:
        1.5rem;

    margin-top:
        0.7rem;

    padding-top:
        0.55rem;

    border-top:
        1px solid var(--border);

}


.economic-event-details span {

    display:
        block;

    font-family:
        var(--tde-font);

    font-size:
        0.62rem;

    font-weight:
        600;

    letter-spacing:
        0.09em;

    color:
        var(--cream-muted);

}


.economic-event-details strong {

    display:
        block;

    margin-top:
        0.15rem;

    font-family:
        var(--tde-font);

    font-size:
        0.88rem;

    font-weight:
        500;

    line-height:
        1.25;

    color:
        var(--cream);

}


/* =====================================================
   SOURCE
   ===================================================== */

.economic-event-source {

    margin-top:
        0.55rem;

    font-family:
        var(--tde-font);

    font-size:
        0.62rem;

    color:
        var(--cream-muted);

    opacity:
        0.8;

}


/* =====================================================
   NEWS
   ===================================================== */

.news-card {
    border-top:
        1px solid var(--border);

    padding:
        0.8rem 0 0.95rem 0;
}

.news-headline {
    display: inline-block;

    font-family:
        var(--tde-font);

    font-size: 1.25rem;

    line-height: 1.35;

    color: #111111 !important;

    text-decoration: none;

    font-weight: 600;

    background: transparent;

    padding: 0;

    margin: 0;
}

.news-scanline {
    color: #444444;
    font-family: var(--tde-font);
    font-size: 0.94rem;
    font-weight: 400;
    line-height: 1.5;
    max-width: 1050px;
    margin-top: 0.3rem;
}

.news-scanline-headline {
    color: #111111 !important;
    font-family: var(--tde-font);
    font-size: 1.25rem;
    font-weight: 600;
    line-height: 1.35;
    text-decoration: none;
}

.news-headline:hover {
    color: #444444 !important;

    text-decoration: underline;
}

.news-meta {
    color:
        var(--cream-muted);

    font-size: 0.78rem;

    margin-top: 0.4rem;

    text-transform: uppercase;

    letter-spacing: 0.04em;
}

.news-description {
    color: #444444;

    font-size: 0.9rem;

    line-height: 1.5;

    margin-top: 0.35rem;

    max-width: 900px;
}


/* =====================================================
   BUTTONS
   ===================================================== */

.stButton > button {
    background-color:
        transparent;

    color: #111111 !important;

    border:
        1px solid var(--border);

    border-radius: 0;

    font-family:
        var(--tde-font);

    transition:
        all 0.15s ease;
}

.stButton > button:hover {
    border-color:
        var(--gold);

    color:
        var(--gold-light);

    background-color:
        var(--navy-light);
}

/* =====================================================
   NEWS PAGINATION
   ===================================================== */

@media (max-width: 768px) {

    /* Keep pagination controls on one horizontal row */
    div[data-testid="stHorizontalBlock"]:has(
        button[key*="news_page_"]
    ) {
        flex-wrap: nowrap !important;
        overflow-x: auto;
        overflow-y: hidden;
        -webkit-overflow-scrolling: touch;
        scrollbar-width: none;
    }

    div[data-testid="stHorizontalBlock"]:has(
        button[key*="news_page_"]
    )::-webkit-scrollbar {
        display: none;
    }

}

/* =====================================================
   NEWS PAGINATION — ACTIVE PAGE
   ===================================================== */

/* Active/current page */
button[kind="primary"] {
    background-color: var(--gold) !important;
    border-color: var(--gold) !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
}

button[kind="secondary"] {
    background-color: #FFFFFF !important;
    border: 1px solid #555555 !important;
    color: #111111 !important;
    border-radius: 0 !important;
}

/* =====================================================
   SELECTBOXES
   ===================================================== */

[data-baseweb="select"] > div {
    background-color:
        var(--navy-light);

    border-color:
        var(--border);

    border-radius: 0;

    color:
        var(--cream);
}

[data-testid="stSelectbox"] [data-testid="stWidgetLabel"],
[data-testid="stSelectbox"] [data-testid="stWidgetLabel"] p,
[data-testid="stSelectbox"] label {
    color: #111111 !important;
    opacity: 1 !important;
    -webkit-text-fill-color: #111111 !important;
}


/* =====================================================
   MAIN SECTION SELECTOR
   ===================================================== */

[data-testid="stButtonGroup"] {
    width: min(100%, 420px) !important;
    margin-inline: auto !important;
}

[data-testid="stButtonGroup"] [data-testid="stWidgetLabel"] {
    width: 100% !important;
    justify-content: center !important;
}

[data-testid="stButtonGroup"] [data-testid="stWidgetLabel"],
[data-testid="stButtonGroup"] [data-testid="stWidgetLabel"] p {
    font-family: var(--tde-font) !important;
    color: #111111 !important;
    -webkit-text-fill-color: #111111 !important;
    opacity: 1 !important;
    font-size: 1.05rem !important;
    font-weight: 600 !important;
    text-align: center !important;
}

[data-testid="stButtonGroup"] button[data-variant="segmented_control"] {
    font-family: var(--tde-font) !important;
    min-height: 3.25rem !important;
    padding-inline: 1.5rem !important;
    background: #FFFFFF !important;
    border-color: #111111 !important;
    box-shadow: none !important;
    color: #111111 !important;
    -webkit-text-fill-color: #111111 !important;
    font-size: 1.05rem !important;
    font-weight: 600 !important;
}

[data-testid="stButtonGroup"] button[data-variant="segmented_control"] * {
    font-family: var(--tde-font) !important;
}

[data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected],
[data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected] * {
    background: #111111 !important;
    border-color: #111111 !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

[data-testid="stButtonGroup"] button[data-variant="segmented_control"]:not([data-selected]),
[data-testid="stButtonGroup"] button[data-variant="segmented_control"]:not([data-selected]) * {
    background: #FFFFFF !important;
    color: #111111 !important;
    -webkit-text-fill-color: #111111 !important;
}

[data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-focus-visible] {
    outline: 2px solid #111111 !important;
    outline-offset: -3px !important;
    box-shadow: none !important;
}


/* =====================================================
   EXPANDERS
   ===================================================== */

[data-testid="stExpander"] {
    background-color: #FFFFFF !important;
    border: 0 !important;
    border-radius: 0;
    box-shadow: none !important;
}

[data-testid="stExpander"] details,
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p {
    background-color: #FFFFFF !important;
    color: #111111 !important;
    -webkit-text-fill-color: #111111 !important;
    border: 0 !important;
    box-shadow: none !important;
}

[data-testid="stExpander"] details {
    border: 1px solid #D8D8D8 !important;
    border-radius: 8px !important;
    overflow: hidden;
}

[data-testid="stExpander"] [data-testid="stDataFrame"] {
    background-color: #FFFFFF !important;
}


/* =====================================================
   LINKS
   ===================================================== */

a {
    color:
        var(--gold-light);
}


/* =====================================================
   HIDE STREAMLIT BRANDING
   ===================================================== */

#MainMenu {
    visibility: hidden;
}

footer {
    visibility: hidden;
}

header {
    background-color:
        transparent;
}

/* =====================================================
   MOBILE OPTIMIZATION
   ===================================================== */

@media (max-width: 768px) {

    /* -----------------------------------------------
       HEADER
       ----------------------------------------------- */

    .tde-header {
        padding-top: 1.5rem;
        padding-bottom: 1rem;
        margin-bottom: 1.25rem;
    }

    .tde-header-row {
        flex-direction: column;
        align-items: flex-start;
        gap: 1rem;
    }

    .tde-title {
        font-size: 2.6rem;
    }

    .tde-subtitle {
        font-size: 0.95rem;
        margin-top: 0.7rem;
        line-height: 1.4;
    }

    .tde-market-status {
        text-align: left;
        padding-bottom: 0;
    }

    .tde-date {
        font-size: 0.85rem;
    }

    .market-open,
    .market-closed {
        font-size: 0.68rem;
    }

    .tde-market-description {
        font-size: 0.65rem;
    }


    /* -----------------------------------------------
       SECTOR ETF TICKER
       ----------------------------------------------- */

    .ticker-wrapper {
        margin-bottom: 1.25rem;
        padding: 0.55rem 0;
    }

    .ticker-item {
        font-size: 0.68rem;
        margin-right: 1.5rem;
    }


    /* -----------------------------------------------
       SECTION HEADERS
       ----------------------------------------------- */

    .section-header {
        margin-top: 2rem;
        margin-bottom: 0.8rem;
        gap: 0.65rem;
    }

    .section-header-title {
        font-size: 1.65rem;
    }

    .section-header-accent {
        font-size: 0.65rem;
    }


    /* -----------------------------------------------
       REGIONAL HEADERS
       ----------------------------------------------- */

    .region-title {
        font-size: 1.2rem;
        margin-top: 1rem;
        margin-bottom: 0.6rem;
    }


    /* -----------------------------------------------
       METRIC CARDS
       ----------------------------------------------- */

    [data-testid="stMetric"] {
        padding: 0.75rem 0.8rem;
    }

    [data-testid="stMetricValue"] {
        font-size: 1.35rem !important;
    }

    [data-testid="stMetricLabel"] {
        font-size: 0.68rem !important;
        letter-spacing: 0.035em;
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
        line-height: 1.2 !important;
        min-height: 2.4em;
        align-items: flex-start !important;
    }

    [data-testid="stMetricLabel"] > div,
    [data-testid="stMetricLabel"] p {
        white-space: normal !important;
        overflow-wrap: anywhere;
        text-overflow: clip !important;
        line-height: 1.2 !important;
    }


    /* -----------------------------------------------
       NEWS
       ----------------------------------------------- */

    .news-card {
        padding: 0.85rem 0 1rem 0;
    }

    .news-headline {
        font-size: 1.05rem;
        line-height: 1.35;
    }

    .news-scanline-headline {
        font-size: 1.05rem;
        line-height: 1.35;
    }

    .news-scanline {
        font-size: 0.84rem;
        line-height: 1.45;
    }

    .news-meta {
        font-size: 0.68rem;
        line-height: 1.4;
    }

    .news-description {
        font-size: 0.82rem;
        line-height: 1.45;
        margin-top: 0.45rem;
    }


    /* -----------------------------------------------
       ECONOMIC EVENTS
       ----------------------------------------------- */

    .economic-event {
        padding: 0.85rem 0 1rem 0;
    }

    .economic-event-top {
        grid-template-columns: 1fr;
        gap: 0.4rem;
    }

    .economic-event-impact {
        text-align: left;
        justify-self: start;
        margin-top: 0.15rem;
    }

    .economic-event-details {
        grid-template-columns: repeat(3, 1fr);
        gap: 0.7rem;
    }

    .economic-event-name {
        font-size: 1rem;
    }

    .economic-event-title {
        font-size: 0.72rem;
    }


    /* -----------------------------------------------
       FOOTER
       ----------------------------------------------- */

    .tde-footer {
        margin-top: 2.5rem;
        padding-bottom: 1.5rem;
        font-size: 0.68rem;
    }

}

</style>
""",
    unsafe_allow_html=True
)

def get_us_market_status():

    eastern = ZoneInfo("America/New_York")
    now = datetime.now(eastern)
    current_time = now.time()

    market_open = time(9, 30)
    market_close = time(16, 0)
    premarket_start = time(4, 0)
    afterhours_end = time(20, 0)

    if now.weekday() >= 5:
        return ("CLOSED", now, "Markets closed")

    if market_open <= current_time < market_close:
        return ("OPEN", now, "Regular session")

    if premarket_start <= current_time < market_open:
        return ("PRE-MARKET", now, "Pre-market trading")

    if market_close <= current_time < afterhours_end:
        return ("AFTER HOURS", now, "After-hours trading")

    return ("CLOSED", now, "Markets closed")

# =========================================================
# HEADER
# =========================================================

# =========================================================
# LIVE MARKET STATUS
# =========================================================

market_status, market_time, market_description = (
    get_us_market_status()
)


date_display = market_time.strftime(
    "%A, %B %d, %Y"
)


status_class = (
    "market-open"
    if market_status == "OPEN"
    else "market-closed"
)


# =========================================================
# HEADER
# =========================================================

header_html = (
    '<div class="tde-header">'

    '<div class="tde-header-row">'

    '<div>'

    '<div class="tde-title">'
    'The Daily <span>Eagle</span>'
    '</div>'

    '<div class="tde-subtitle">'
    'Every number on this page today, '
    'sectioned like the morning paper.'
    '</div>'

    '</div>'

    '<div class="tde-market-status">'

    f'<div class="tde-date">'
    f'{date_display}'
    f'</div>'

    f'<div class="{status_class}">'
    f'US MARKETS: {market_status}'
    f'</div>'

    f'<div class="tde-market-description">'
    f'{market_description}'
    f'</div>'

    '</div>'

    '</div>'

    '</div>'
)


def render_sector_etf_ticker():
    ticker_data = get_sector_etf_ticker_data()
    if ticker_data.empty:
        return

    ticker_items = []
    for _, row in ticker_data.iterrows():
        sector = row["sector"]
        ticker = row["ticker"]
        price = row["price"]
        change = row["change_pct"]

        if pd.notna(change):
            change_text = f"{change:+.2f}%"
            if change > 0:
                change_class = "up"
            elif change < 0:
                change_class = "down"
            else:
                change_class = "flat"
        else:
            change_text = "N/A"
            change_class = "flat"

        ticker_items.append(
            f'<span class="ticker-item">'
            f'<strong>{sector}</strong> '
            f'{ticker} '
            f'{price:,.2f} '
            f'<span class="ticker-change {change_class}">'
            f'{change_text}'
            f'</span>'
            f'</span>'
        )

    ticker_string = " · ".join(ticker_items)
    ticker_html = (
        '<div class="ticker-wrapper">'
        '<div class="ticker-track">'
        f'<div class="ticker-content">{ticker_string}</div>'
        f'<div class="ticker-content">{ticker_string}</div>'
        '</div>'
        '</div>'
    )
    st.markdown(ticker_html, unsafe_allow_html=True)


render_sector_etf_ticker()

st.markdown(
    header_html,
    unsafe_allow_html=True
)

# =========================================================
# MAIN SECTION NAVIGATION
# =========================================================
with st.container(horizontal=True, horizontal_alignment="center"):
    selected_view = st.segmented_control(
        "Choose a section",
        ["Markets", "News"],
        default="Markets",
        key="main_view",
        required=True,
        width="content",
    )

if selected_view == "Markets":
    st.markdown(
        '<div class="section-header">'
        '<div class="section-header-title">'
        'Global Equity Markets'
        '</div>'
        '<div class="section-header-accent">'
        'Markets'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )

    for region, instruments in INDICES.items():

        st.markdown(
            f'<div class="region-title">{region}</div>',
            unsafe_allow_html=True
        )

        market_data = get_market_data(instruments)

        columns = st.columns(4)

        for i, row in market_data.iterrows():

            with columns[i % 4]:

                value = row["value"]
                change = row["change_pct"]

                if pd.notna(value):

                    st.metric(
                        label=row["name"],
                        value=f"{value:,.2f}",
                        delta=(
                            f"{change:+.2f}%"
                            if pd.notna(change)
                            else "N/A"
                        )
                    )

                else:

                    st.metric(
                        label=row["name"],
                        value="N/A"
                    )

        sources = sorted(market_data["source"].dropna().unique()) if not market_data.empty else []
        if sources:
            st.caption(f"Source: {', '.join(sources)}")


    # =========================================================
    # US TREASURY YIELDS
    # =========================================================

    st.divider()

    st.markdown(
        '<div class="section-header">'
        '<div class="section-header-title">'
        'US Treasury Yields'
        '</div>'
        '<div class="section-header-accent">'
        'Rates'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )


    treasury_data = get_treasury_data()

    columns = st.columns(4)

    for i, row in treasury_data.iterrows():

        with columns[i % 4]:

            if pd.notna(row["yield"]):

                st.metric(
                    label=f"US Treasury {row['maturity']}",
                    value=f"{row['yield']:.2f}%",
                    delta=(
                        f"{row['change_bp']:+.1f} bp"
                        if pd.notna(row["change_bp"])
                        else "N/A"
                    )
                )

            else:

                st.metric(
                    label=f"US Treasury {row['maturity']}",
                    value="N/A"
                )

    sources = sorted(treasury_data["source"].dropna().unique()) if not treasury_data.empty else []
    dates = sorted(treasury_data["date"].dropna().unique()) if not treasury_data.empty else []
    if sources:
        st.caption(f"Source: {', '.join(sources)} · {', '.join(dates)}")


    # =========================================================
    # YIELD CURVE
    # =========================================================

    st.subheader("Yield Curve")

    yield_curve = create_yield_curve(
        treasury_data
    )

    st.plotly_chart(
        yield_curve,
        use_container_width=True
    )


    # =========================================================
    # KEY TREASURY SPREADS
    # =========================================================

    st.subheader("Key Treasury Spreads")

    try:

        yields = dict(
            zip(
                treasury_data["maturity"],
                treasury_data["yield"]
            )
        )

        spread_2s10s = (
            yields["10Y"]
            - yields["2Y"]
        ) * 100

        spread_5s30s = (
            yields["30Y"]
            - yields["5Y"]
        ) * 100

        columns = st.columns(2)

        with columns[0]:

            st.metric(
                "2s10s",
                f"{spread_2s10s:+.1f} bp"
            )

            st.caption(
                "10Y Treasury yield minus 2Y Treasury yield"
            )

        with columns[1]:

            st.metric(
                "5s30s",
                f"{spread_5s30s:+.1f} bp"
            )

            st.caption(
                "30Y Treasury yield minus 5Y Treasury yield"
            )

    except Exception:

        st.warning(
            "Treasury spread data is currently unavailable."
        )


    # =========================================================
    # COMMODITIES
    # =========================================================

    st.divider()

    st.markdown(
        '<div class="section-header">'
        '<div class="section-header-title">'
        'Major Commodities'
        '</div>'
        '<div class="section-header-accent">'
        'Prices'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )


    commodity_data = get_commodity_data()

    columns = st.columns(3)

    for i, row in commodity_data.iterrows():

        with columns[i % 3]:

            if pd.notna(row["value"]):

                st.metric(
                    label=row["name"],
                    value=f"{row['value']:,.2f}",
                    delta=(
                        f"{row['change_pct']:+.2f}%"
                        if pd.notna(row["change_pct"])
                        else "N/A"
                    )
                )

            else:

                st.metric(
                    label=row["name"],
                    value="N/A"
                )

    sources = sorted(commodity_data["source"].dropna().unique()) if not commodity_data.empty else []
    if sources:
        st.caption(f"Source: {', '.join(sources)}")


    # =========================================================
    # ECONOMIC EVENTS
    # =========================================================

    st.divider()

    st.markdown(
        '<div class="section-header">'
        '<div class="section-header-title">'
        'Economic Events'
        '</div>'
        '<div class="section-header-accent">'
        'Macro'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )


    economic_data = get_economic_calendar()
    event_blocks = []


    if economic_data.empty:

        if economic_data.attrs.get("load_error"):
            st.warning("The economic calendar feed is temporarily unavailable.")
            st.button(
                "Retry calendar",
                key="retry_economic_calendar",
                on_click=get_economic_calendar.clear,
            )
        else:
            st.info("No major economic events are scheduled for this week.")

    else:

        # -----------------------------------------------------
        # FILTERS
        # -----------------------------------------------------

        col1, col2 = st.columns(2)

        with col1:

            impact_options = [
                "All",
                "high",
                "medium",
                "low"
            ]

            selected_impact = st.selectbox(
                "Impact",
                impact_options,
                key="economic_impact"
            )

        with col2:

            categories = [
                "All"
            ] + sorted(
                economic_data["category"]
                .dropna()
                .unique()
                .tolist()
            )

            selected_category = st.selectbox(
                "Category",
                categories,
                key="economic_category"
            )


        # -----------------------------------------------------
        # APPLY FILTERS
        # -----------------------------------------------------

        filtered_data = economic_data.copy()


        if selected_impact != "All":

            filtered_data = filtered_data[
                filtered_data["impact"]
                .fillna("")
                .str.lower()
                == selected_impact
            ]


        if selected_category != "All":

            filtered_data = filtered_data[
                filtered_data["category"]
                == selected_category
            ]


        # -----------------------------------------------------
        # SORT
        # -----------------------------------------------------

        filtered_data = filtered_data.sort_values(
            by=[
                "date",
                "time_et"
            ],
            na_position="last"
        )


        # -----------------------------------------------------
        # SHOW / HIDE STATE
        # -----------------------------------------------------

        if "show_all_events" not in st.session_state:

            st.session_state.show_all_events = False


        # -----------------------------------------------------
        # FIVE EVENTS BY DEFAULT
        # -----------------------------------------------------

        if st.session_state.show_all_events:

            events_to_display = filtered_data

        else:

            events_to_display = filtered_data.head(5)


       # -----------------------------------------------------
        # DISPLAY EVENTS
        # -----------------------------------------------------

        last_event_day = None
        for _, row in events_to_display.iterrows():

            event_date = row["date"]

            parsed_date = pd.to_datetime(event_date, errors="coerce")
            if pd.notna(parsed_date):
                event_day_key = parsed_date.strftime("%Y-%m-%d")
                event_day_label = (
                    f"{parsed_date.strftime('%A')} · "
                    f"{parsed_date.strftime('%b')} {parsed_date.day}"
                )
            else:
                event_day_key = "date-unavailable"
                event_day_label = "Date unavailable"

            if event_day_key != last_event_day:
                event_blocks.append(
                    f'<div class="economic-event-day">{escape(event_day_label)}</div>'
                )
                last_event_day = event_day_key

            event_time = row["time_et"]

            if (
                pd.isna(event_time)
                or event_time is None
                or str(event_time).strip() == ""
            ):

                event_time = "All day"


            impact = (
                str(row["impact"]).upper()
                if pd.notna(row["impact"])
                else "N/A"
            )
            impact_key = impact.lower()
            impact_class = (
                f"impact-{impact_key}"
                if impact_key in {"high", "medium", "low"}
                else "impact-na"
            )
            event_card_class = (
                "economic-event economic-event-high"
                if impact_key == "high"
                else "economic-event"
            )


            event_name = (
                str(row["event"])
                if pd.notna(row["event"])
                else "Economic Event"
            )


            title = (
                str(row["title"])
                if pd.notna(row["title"])
                else ""
            )


            event_url = (
                str(row["source_url"])
                if "source_url" in row.index
                and pd.notna(row["source_url"])
                else ""
            )

            details = []
            for detail_label, detail_key in (
                ("CONSENSUS", "consensus"),
                ("PREVIOUS", "previous"),
                ("ACTUAL", "actual"),
            ):
                detail_value = row.get(detail_key)
                if pd.isna(detail_value):
                    continue
                detail_text = str(detail_value).strip()
                if detail_text.lower() in {"", "—", "-", "none", "nan", "n/a"}:
                    continue
                details.append(
                    f'<div><span>{detail_label}</span>'
                    f'<strong>{escape(detail_text)}</strong></div>'
                )
            details_html = (
                f'<div class="economic-event-details">{"".join(details)}</div>'
                if details
                else ""
            )


            # -------------------------------------------------
            # EVENT HEADLINE LINK
            # -------------------------------------------------

            if event_url:

                event_name_html = (
                    f'<a '
                    f'class="economic-event-link" '
                    f'href="{escape(event_url, quote=True)}" '
                    f'target="_blank" '
                    f'rel="noopener noreferrer">'
                    f'{escape(event_name)}'
                    f'</a>'
                )

            else:

                event_name_html = (
                    f'<span class="economic-event-link">'
                    f'{escape(event_name)}'
                    f'</span>'
                )


            # -------------------------------------------------
            # BUILD EVENT
            # -------------------------------------------------

            event_html = (

                f'<div class="{event_card_class}">'

                '<div class="economic-event-top">'

                f'<div class="economic-event-date">'
                f'{escape(str(event_time))}'
                f'</div>'

                f'<div class="economic-event-name">'
                f'{event_name_html}'

                f'<div class="economic-event-title">'
                f'{escape(title)}'
                f'</div>'

                f'</div>'

                f'<div class="economic-event-impact {impact_class}">'
                f'{impact}'
                f'</div>'

                '</div>'

                f'{details_html}'

                '</div>'
            )


            event_blocks.append(event_html)


    # -------------------------------------------------
    # RENDER ALL EVENTS TOGETHER
    # -------------------------------------------------

    if event_blocks:

        st.markdown(
            "".join(event_blocks),
            unsafe_allow_html=True
        )
        # -----------------------------------------------------
        # SHOW MORE / SHOW LESS
        # -----------------------------------------------------

        if len(filtered_data) > 5:

            if not st.session_state.show_all_events:

                if st.button(
                    f"Show more ({len(filtered_data) - 5} additional events)",
                    use_container_width=True,
                    key="show_more_economic_events"
                ):

                    st.session_state.show_all_events = True

                    st.rerun()

            else:

                if st.button(
                    "Show less",
                    use_container_width=True,
                    key="show_less_economic_events"
                ):

                    st.session_state.show_all_events = False

                    st.rerun()

elif selected_view == "News":
    # NEWS
    # =========================================================

    st.markdown(
        '<div class="section-header">'
        '<div class="section-header-title">'
        'News'
        '</div>'
        '<div class="section-header-accent">'
        'The Morning Brief'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )


    news_data = get_news()


    if news_data.empty:

        st.warning(
            "News data is currently unavailable."
        )

    else:

        news_categories = [
            "Markets",
            "Macro & Central Banks",
            "Investment Banking & M&A",
            "Technology",
            "Energy & Commodities",
            "Financial Services",
            "Miscellaneous"
        ]

        # -----------------------------------------------------
        # TOP NEWS SWEEP: rank across the whole news set while
        # reserving room for more than one category.
        # -----------------------------------------------------

        top_stories = []
        stories_per_category = {}
        top_rank_column = (
            "top_rank_score"
            if "top_rank_score" in news_data.columns
            else "rank_score"
        )
        top_candidates = news_data.sort_values(
            by=[top_rank_column, "published"],
            ascending=[False, False],
            na_position="last",
        )
        for _, row in top_candidates.iterrows():
            category = row.get("category", "Miscellaneous")
            if stories_per_category.get(category, 0) >= 2:
                continue
            if any(
                same_news_event(row["title"], selected["title"])
                for selected in top_stories
            ):
                continue

            top_stories.append(row)
            stories_per_category[category] = stories_per_category.get(category, 0) + 1
            if len(top_stories) == 10:
                break

        st.markdown(
            '<div class="region-title">Top · Quick scan</div>',
            unsafe_allow_html=True
        )

        for row in top_stories:
            title = row["title"]
            url = row["url"]
            description = str(row.get("description", "") or "").strip()
            source = row["source"]
            category = row.get("category", "News")
            published = row["published"]

            if pd.notna(published):
                try:
                    published_text = published.strftime("%b %d · %I:%M %p UTC")
                except Exception:
                    published_text = str(published)
            else:
                published_text = "Time unavailable"

            scan_line = get_scan_line(description, title)
            safe_title = escape(str(title))
            safe_category = escape(str(category))
            safe_source = escape(str(source))
            safe_published = escape(str(published_text))
            safe_url = escape(str(url), quote=True) if url else ""
            if scan_line:
                scanline_html = f'<div class="news-scanline">{escape(scan_line)}</div>'
                headline_html = (
                    f'<a class="news-headline" href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_title}</a>'
                    if safe_url
                    else f'<div class="news-headline">{safe_title}</div>'
                )
            else:
                scanline_html = ""
                headline_html = (
                    f'<a class="news-scanline-headline" href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_title}</a>'
                    if safe_url
                    else f'<div class="news-scanline-headline">{safe_title}</div>'
                )

            st.markdown(
                '<div class="news-card">'
                f'{headline_html}'
                f'{scanline_html}'
                f'<div class="news-meta">{safe_category} · {safe_source} · {safe_published}</div>'
                '</div>',
                unsafe_allow_html=True
            )


        # =====================================================
        # NEWS DISPLAY FUNCTION
        # =====================================================

        def display_news_section(
            category,
            data
        ):

            category_data = data[
                data["category"]
                == category
            ].copy()


            if category_data.empty:

                return


            st.markdown(
                f'<div class="region-title">{category}</div>',
                unsafe_allow_html=True
            )


            # -------------------------------------------------
            # SESSION STATE KEYS
            # -------------------------------------------------

            category_key = (
                category
                .lower()
                .replace(" ", "_")
                .replace("&", "and")
            )

            page_key = (
                f"news_page_{category_key}"
            )


            if page_key not in st.session_state:

                st.session_state[
                    page_key
                ] = 1


            page_size = 5


            # -------------------------------------------------
            # ALL STORIES AVAILABLE THROUGH PAGINATION
            # -------------------------------------------------

            visible_data = category_data.copy()

            # -------------------------------------------------
            # TOTAL PAGES
            # -------------------------------------------------

            total_pages = max(
                1,
                (
                    len(visible_data)
                    + page_size
                    - 1
                )
                // page_size
            )


            if (
                st.session_state[page_key]
                > total_pages
            ):

                st.session_state[
                    page_key
                ] = total_pages


            current_page = (
                st.session_state[
                    page_key
                ]
            )


            start = (
                current_page - 1
            ) * page_size


            end = (
                start
                + page_size
            )


            page_data = visible_data.iloc[
                start:end
            ]


            # -------------------------------------------------
            # DISPLAY STORIES
            # -------------------------------------------------

            for _, row in page_data.iterrows():

                title = row["title"]

                url = row["url"]

                source = row["source"]

                description = row["description"]

                published = row["published"]


                # -------------------------------------------------
                # PUBLICATION TIME
                # -------------------------------------------------

                if pd.notna(published):

                    try:

                        published_text = (
                            published.strftime(
                                "%b %d, %Y · %I:%M %p UTC"
                            )
                        )

                    except Exception:

                        published_text = str(
                            published
                        )

                else:

                    published_text = (
                        "Publication time unavailable"
                    )


                scan_line = get_scan_line(description, title)
                safe_title = escape(str(title))
                safe_source = escape(str(source))
                safe_published = escape(str(published_text))
                safe_url = escape(str(url), quote=True) if url else ""
                if scan_line:
                    scanline_html = f'<div class="news-scanline">{escape(scan_line)}</div>'
                    headline_html = (
                        f'<a class="news-headline" href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_title}</a>'
                        if safe_url
                        else f'<div class="news-headline">{safe_title}</div>'
                    )
                else:
                    scanline_html = ""
                    headline_html = (
                        f'<a class="news-scanline-headline" href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_title}</a>'
                        if safe_url
                        else f'<div class="news-scanline-headline">{safe_title}</div>'
                    )

                st.markdown(
                    '<div class="news-card">'
                    f'{headline_html}'
                    f'{scanline_html}'
                    f'<div class="news-meta">{safe_source} · {safe_published}</div>'
                    '</div>',
                    unsafe_allow_html=True
                )


            # -------------------------------------------------
            # PAGINATION
            # -------------------------------------------------

            if total_pages > 1:

                max_visible_pages = 6

                # Determine which page numbers to display
                if total_pages <= max_visible_pages:

                    page_numbers = list(
                        range(1, total_pages + 1)
                    )

                elif current_page <= 3:

                    page_numbers = list(
                        range(1, max_visible_pages + 1)
                    )

                elif current_page >= total_pages - 2:

                    page_numbers = list(
                        range(
                            total_pages - max_visible_pages + 1,
                            total_pages + 1
                        )
                    )

                else:

                    page_numbers = list(
                        range(
                            current_page - 2,
                            current_page + 4
                        )
                    )


                # Previous + page numbers + next
                pagination_columns = st.columns(
                    len(page_numbers) + 2
                )


                # -------------------------------------------------
                # PREVIOUS
                # -------------------------------------------------

                with pagination_columns[0]:

                    if st.button(
                        "‹",
                        key=f"{page_key}_prev",
                        disabled=(
                            current_page == 1
                        )
                    ):

                        st.session_state[
                            page_key
                        ] -= 1

                        st.rerun()


                # -------------------------------------------------
                # PAGE NUMBERS
                # -------------------------------------------------

                for index, page_number in enumerate(
                    page_numbers,
                    start=1
                ):

                    with pagination_columns[index]:

                        if st.button(
                            str(page_number),
                            key=(
                                f"{page_key}_"
                                f"{page_number}"
                            ),
                            type=(
                                "primary"
                                if page_number == current_page
                                else "secondary"
                            )
                        ):

                            st.session_state[
                                page_key
                            ] = page_number

                            st.rerun()


                # -------------------------------------------------
                # NEXT
                # -------------------------------------------------

                with pagination_columns[-1]:

                    if st.button(
                        "›",
                        key=f"{page_key}_next",
                        disabled=(
                            current_page == total_pages
                        )
                    ):

                        st.session_state[
                            page_key
                        ] += 1

                        st.rerun()



            st.markdown(
                "<br>",
                unsafe_allow_html=True
            )


        # =====================================================
        # DISPLAY NEWS CATEGORIES
        # =====================================================

        for category in news_categories:

            display_news_section(
                category,
                news_data
            )

if selected_view == "Markets":
    # RAW MARKET DATA
    # =========================================================

    with st.expander("View market data"):

        market_data_display = market_data.style.set_properties(
            **{"background-color": "#FFFFFF", "color": "#111111"}
        ).set_table_styles([
            {"selector": "th", "props": [("background-color", "#F0F0F0"), ("color", "#111111")]},
            {"selector": "td", "props": [("background-color", "#FFFFFF"), ("color", "#111111")]},
        ])

        st.table(market_data_display, width="stretch")


st.markdown(
    '<div class="tde-footer">Developed by Samiksh and his close friend ChatGPT</div>',
    unsafe_allow_html=True
)
