import re
import math
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import requests

import feedparser
import pandas as pd
import streamlit as st
from dateutil import parser as date_parser

from data.news_sources import NEWS_SOURCES


# =========================================================
# FINANCE KEYWORDS
# =========================================================

FINANCE_KEYWORDS = [
    "stock",
    "stocks",
    "equity",
    "equities",
    "share",
    "shares",
    "s&p",
    "nasdaq",
    "dow",
    "russell",
    "futures",
    "bond",
    "bonds",
    "treasury",
    "yield",
    "yields",
    "credit",
    "spread",
    "spreads",
    "forex",
    "currency",
    "dollar",
    "federal reserve",
    "fed",
    "ecb",
    "bank of england",
    "bank of japan",
    "interest rate",
    "interest rates",
    "inflation",
    "cpi",
    "ppi",
    "pce",
    "gdp",
    "unemployment",
    "jobs",
    "payrolls",
    "tariff",
    "tariffs",
    "earnings",
    "revenue",
    "profit",
    "profits",
    "guidance",
    "acquisition",
    "acquisitions",
    "merger",
    "mergers",
    "m&a",
    "ipo",
    "buyback",
    "dividend",
    "debt",
    "bankruptcy",
    "downgrade",
    "upgrade",
    "oil",
    "crude",
    "wti",
    "brent",
    "gold",
    "silver",
    "copper",
    "natural gas",
    "bank",
    "banks",
    "financial",
    "finance",
    "private equity",
    "venture capital",
    "hedge fund",
]

# Headline signals for consequential developments. These are intentionally
# explicit phrases so generic finance wording does not look like major news.
TOP_IMPACT_SIGNALS = {
    "central_bank_decision": (
        3.0,
        ("rate decision", "rate hike", "rate cut", "holds rates", "raises rates",
         "cuts rates", "central bank policy", "emergency meeting"),
    ),
    "economic_release": (
        2.5,
        ("inflation rate", "consumer price index", "producer price index", "jobs report",
         "payrolls", "unemployment rate", "gdp growth", "economic growth", "retail sales"),
    ),
    "market_wide_move": (
        2.5,
        ("market selloff", "markets sell off", "stocks plunge", "stocks tumble",
         "stocks rally", "market rally", "record high", "record low", "trading halt"),
    ),
    "major_corporate_event": (
        1.8,
        ("earnings forecast", "profit warning", "cuts forecast", "raises forecast",
         "files for bankruptcy", "chapter 11", "agrees to acquire", "takeover bid",
         "merger agreement", "initial public offering", "mass layoffs"),
    ),
    "commodity_supply": (
        1.5,
        ("opec", "oil supply", "production cut", "supply disruption", "pipeline shutdown",
         "strait of hormuz", "natural gas prices"),
    ),
}

EVENT_TITLE_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "after", "amid", "before", "by", "for",
    "from", "in", "into", "is", "its", "of", "on", "over", "the", "to", "with",
    "market", "markets", "stock", "stocks", "share", "shares", "bond", "bonds",
    "investor", "investors", "says", "said", "show", "why", "what", "how",
}


# =========================================================
# NEWS CATEGORY KEYWORDS
# =========================================================

CATEGORY_KEYWORDS = {

    "Macro & Central Banks": [
        "federal reserve",
        "fed ",
        "fed's",
        "powell",
        "ecb",
        "bank of england",
        "bank of japan",
        "central bank",
        "interest rate",
        "interest rates",
        "rate cut",
        "rate hike",
        "inflation",
        "cpi",
        "ppi",
        "pce",
        "gdp",
        "unemployment",
        "payrolls",
        "jobs report",
        "tariff",
        "tariffs",
        "fiscal",
        "monetary policy",
    ],

    "Investment Banking & M&A": [
        "acquisition",
        "acquire",
        "acquires",
        "acquired",
        "merger",
        "mergers",
        "m&a",
        "takeover",
        "takeover bid",
        "buyout",
        "leveraged buyout",
        "lbo",
        "ipo",
        "initial public offering",
        "secondary offering",
        "follow-on offering",
        "equity offering",
        "debt offering",
        "bond offering",
        "capital raise",
        "capital raising",
        "private equity",
        "venture capital",
        "activist investor",
        "activist campaign",
        "shareholder activism",
        "strategic investment",
        "minority stake",
        "majority stake",
        "spin-off",
        "spinoff",
        "divestiture",
        "divestment",
        "restructuring",
        "bankruptcy",
        "chapter 11",
        "recapitalization",
        "joint venture",
        "dealmaking",
    ],

    "Technology": [
        "artificial intelligence",
        " ai ",
        "semiconductor",
        "semiconductors",
        "chip",
        "chips",
        "software",
        "cloud",
        "data center",
        "data centers",
        "cybersecurity",
        "robotics",
        "openai",
        "nvidia",
        "microsoft",
        "apple",
        "google",
        "alphabet",
        "amazon",
        "meta",
        "oracle",
    ],

    "Energy & Commodities": [
        "oil",
        "crude",
        "wti",
        "brent",
        "natural gas",
        "lng",
        "gold",
        "silver",
        "copper",
        "commodity",
        "commodities",
        "opec",
        "mining",
    ],

    "Financial Services": [
        "bank",
        "banks",
        "banking",
        "lender",
        "lending",
        "private equity",
        "hedge fund",
        "asset manager",
        "asset management",
        "wealth management",
        "insurance",
        "brokerage",
        "credit card",
    ],

    "Markets": [
        "stock",
        "stocks",
        "equity",
        "equities",
        "s&p",
        "nasdaq",
        "dow",
        "russell",
        "futures",
        "treasury",
        "bond",
        "bonds",
        "yield",
        "yields",
        "forex",
        "currency",
        "dollar",
        "market rally",
        "market selloff",
        "bull market",
        "bear market",
    ],
}


# =========================================================
# SPORTS KEYWORDS
# =========================================================

SPORTS_KEYWORDS = [
    "ufc",
    "mma",
    "nfl",
    "nba",
    "nhl",
    "mlb",
    "ncaa",
    "college football",
    "college basketball",
    "football",
    "basketball",
    "baseball",
    "hockey",
    "soccer",
    "premier league",
    "champions league",
    "world cup",
    "super bowl",
    "touchdown",
    "quarterback",
    "coach",
    "head coach",
    "athlete",
    "olympics",
    "olympic",
    "wrestling",
]


# =========================================================
# TEXT CLEANING
# =========================================================

def clean_text(text):

    if not text:
        return ""

    text = re.sub(
        r"<[^<]+?>",
        " ",
        str(text)
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


def get_scan_line(description, title="", max_chars=240):
    """Return a short, source-written first sentence for scanning a story."""
    text = clean_text(description)
    if not text:
        return ""

    text = re.sub(r"\s*\(Source:\s*[^)]*\)", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip()
    first_sentence = re.split(
        r"(?<=[.!?])\s+(?=[A-Z0-9\"“])",
        text,
        maxsplit=1,
    )[0].strip()

    if not first_sentence or normalize_title(first_sentence) == normalize_title(title):
        return ""

    if len(first_sentence) > max_chars:
        shortened = first_sentence[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;:")
        first_sentence = f"{shortened}…"

    return first_sentence


def normalize_title(title):

    title = clean_text(title).lower()

    title = re.sub(
        r"[^\w\s]",
        "",
        title
    )

    title = re.sub(
        r"\s+",
        " ",
        title
    )

    return title.strip()


# =========================================================
# DATE PARSING
# =========================================================

def parse_published_date(value):

    if not value:
        return pd.NaT

    try:

        parsed = date_parser.parse(value)

        if parsed.tzinfo is None:

            parsed = parsed.replace(
                tzinfo=timezone.utc
            )

        return parsed.astimezone(
            timezone.utc
        )

    except Exception:

        return pd.NaT


# =========================================================
# RSS FEED FETCHING
# =========================================================

def fetch_feed(
    source,
    feed_category
):

    if not source.get("url"):
        return []

    try:
        response = requests.get(source["url"], timeout=8)
        response.raise_for_status()
        feed = feedparser.parse(response.content)

        articles = []

        for entry in feed.entries:

            title = clean_text(
                entry.get(
                    "title",
                    ""
                )
            )

            description = clean_text(
                entry.get(
                    "summary",
                    entry.get(
                        "description",
                        ""
                    )
                )
            )

            url = entry.get(
                "link",
                ""
            )

            published_raw = entry.get(
                "published",
                entry.get(
                    "updated",
                    ""
                )
            )

            published = parse_published_date(
                published_raw
            )

            if not title or not url:
                continue

            articles.append({

                "title": title,

                "normalized_title":
                    normalize_title(
                        title
                    ),

                "description":
                    description,

                "url":
                    url,

                "published":
                    published,

                "published_raw":
                    published_raw,

                "source":
                    source["name"],

                "source_priority":
                    source.get(
                        "priority",
                        1
                    ),

                "feed_category":
                    feed_category,
            })

        return articles

    except Exception:

        return []


# =========================================================
# FINANCE RELEVANCE SCORE
# =========================================================

def calculate_finance_score(
    title,
    description,
    feed_category
):

    text = (
        f" {title} {description} "
    ).lower()

    # Cap the keyword contribution so a long description cannot dominate
    # the ordering simply by repeating financial terms.
    score = min(
        4,
        sum(keyword in text for keyword in FINANCE_KEYWORDS),
    )

    # Finance-specific feeds get
    # a small relevance boost.

    if feed_category in [
        "markets",
        "business",
        "macro",
        "commodities",
    ]:

        score += 1

    return score


# =========================================================
# CATEGORY SCORING
# =========================================================

def calculate_category_scores(
    title,
    description
):

    text = (
        f" {title} {description} "
    ).lower()

    scores = {}

    for (
        category,
        keywords
    ) in CATEGORY_KEYWORDS.items():

        score = 0

        for keyword in keywords:

            if keyword in text:
                score += 1

        scores[category] = score

    return scores


# =========================================================
# ARTICLE CLASSIFICATION
# =========================================================

def classify_article(
    title,
    description,
    feed_category
):

    title_text = clean_text(title).lower()
    description_text = clean_text(description).lower()

    text = (
        f" {title_text} {description_text} "
    )

    # -----------------------------------------------------
    # SPORTS FILTER
    # -----------------------------------------------------

    if any(
        keyword in text
        for keyword in SPORTS_KEYWORDS
    ):
        return "Miscellaneous"

    # -----------------------------------------------------
    # INVESTMENT BANKING / M&A
    # -----------------------------------------------------
    #
    # We intentionally require the headline to contain
    # explicit transaction / capital-markets language.
    # This keeps unrelated stories out of the IB section.
    #

    ib_headline_keywords = [

        # M&A
        "acquisition",
        "acquires",
        "acquire",
        "acquired",
        "merger",
        "mergers",
        "m&a",
        "takeover",
        "takeover bid",
        "buyout",
        "leveraged buyout",
        "lbo",

        # Equity / capital markets
        "ipo",
        "initial public offering",
        "secondary offering",
        "follow-on offering",
        "follow on offering",
        "equity offering",
        "debt offering",
        "bond offering",
        "capital raise",
        "capital raising",

        # Private capital
        "private equity",
        "venture capital",

        # Activism / ownership
        "activist investor",
        "activist campaign",
        "shareholder activism",
        "strategic investment",
        "minority stake",
        "majority stake",

        # Corporate actions
        "spin-off",
        "spinoff",
        "divestiture",
        "divestment",
        "recapitalization",
        "joint venture",

        # Restructuring
        "restructuring",
        "bankruptcy",
        "chapter 11",
    ]

    if any(
        keyword in title_text
        for keyword in ib_headline_keywords
    ):

        return "Investment Banking & M&A"

    # -----------------------------------------------------
    # OTHER CATEGORIES
    # -----------------------------------------------------

    scores = calculate_category_scores(
        title,
        description
    )

    best_category = max(
        scores,
        key=scores.get
    )

    best_score = scores[
        best_category
    ]

    if best_score > 0:

        return best_category

    # -----------------------------------------------------
    # FALLBACK
    # -----------------------------------------------------

    fallback_categories = {

        "markets":
            "Markets",

        "business":
            "Miscellaneous",

        "technology":
            "Technology",

        "macro":
            "Macro & Central Banks",

        "commodities":
            "Energy & Commodities",

        "misc":
            "Miscellaneous",
    }

    return fallback_categories.get(
        feed_category,
        "Miscellaneous"
    )


# =========================================================
# RECENCY SCORE
# =========================================================

def calculate_recency_score(
    published
):

    if pd.isna(published):

        return 0

    now = datetime.now(
        timezone.utc
    )

    age_hours = (
        now - published
    ).total_seconds() / 3600

    # Smooth decay avoids sharp ranking cliffs at arbitrary age thresholds.
    # A story's freshness influence halves roughly every 24 hours.
    age_hours = max(0, age_hours)
    return 4 * math.exp(-math.log(2) * age_hours / 24)


def calculate_impact_score(title):
    """Score explicit high-impact event language in the headline."""
    headline = clean_text(title).lower()
    return sum(
        weight
        for weight, terms in TOP_IMPACT_SIGNALS.values()
        if any(term in headline for term in terms)
    )


def same_news_event(first_title, second_title):
    """Conservatively identify headlines that describe the same event."""
    def tokens(title):
        return {
            token for token in re.findall(r"[a-z0-9]+", clean_text(title).lower())
            if len(token) > 2 and token not in EVENT_TITLE_STOPWORDS
        }

    first = tokens(first_title)
    second = tokens(second_title)
    shared = len(first & second)
    if shared < 2:
        return False
    return shared / min(len(first), len(second)) >= 0.65


# =========================================================
# OVERALL RANKING SCORE
# =========================================================

def calculate_rank_score(
    row
):
    relevance = row["category_relevance_score"]
    source_confidence = min(float(row["source_priority"]), 5) * 0.15
    return row["recency_score"] * 1.8 + relevance * 1.5 + source_confidence


def calculate_top_rank_score(row):
    """Give TOP more weight to consequential events than ordinary recency."""
    relevance = row["finance_score"]
    source_confidence = min(float(row["source_priority"]), 5) * 0.2
    return (
        row["impact_score"] * 3
        + relevance * 1.5
        + row["recency_score"]
        + source_confidence
    )


# =========================================================
# MAIN NEWS FUNCTION
# =========================================================

@st.cache_data(ttl=1800, show_spinner=False)
def get_news():

    all_articles = []

    # -----------------------------------------------------
    # FETCH ALL RSS SOURCES
    # -----------------------------------------------------

    jobs = []
    with ThreadPoolExecutor(max_workers=12) as executor:
        for feed_category, sources in NEWS_SOURCES.items():
            for source in sources:
                if source.get("url"):
                    jobs.append(executor.submit(fetch_feed, source, feed_category))
        for job in as_completed(jobs):
            try:
                all_articles.extend(job.result())
            except Exception:
                continue

    if not all_articles:

        return pd.DataFrame()

    # -----------------------------------------------------
    # CREATE DATAFRAME
    # -----------------------------------------------------

    df = pd.DataFrame(
        all_articles
    )

    # -----------------------------------------------------
    # REMOVE BLANK TITLES
    # -----------------------------------------------------

    df = df[
        df["title"].notna()
    ]

    df = df[
        df["title"].str.strip()
        != ""
    ]

    # When multiple feeds carry the same headline, retain the newest copy
    # from the highest-priority configured source instead of whichever feed
    # happened to finish fetching first.
    df = df.sort_values(
        by=["source_priority", "published"],
        ascending=[False, False],
        na_position="last",
    )

    # -----------------------------------------------------
    # REMOVE DUPLICATE HEADLINES
    # -----------------------------------------------------

    df = df.drop_duplicates(
        subset=[
            "normalized_title"
        ],
        keep="first"
    )

    # -----------------------------------------------------
    # FINANCIAL RELEVANCE
    # -----------------------------------------------------

    df["finance_score"] = (
        df.apply(
            lambda row:
                calculate_finance_score(
                    row["title"],
                    row["description"],
                    row["feed_category"]
                ),
            axis=1
        )
    )

    # -----------------------------------------------------
    # ARTICLE CATEGORY
    # -----------------------------------------------------

    df["category"] = (
        df.apply(
            lambda row:
                classify_article(
                    row["title"],
                    row["description"],
                    row["feed_category"]
                ),
            axis=1
        )
    )

    # Category feeds use relevance to their assigned section; TOP uses
    # broad financial relevance plus explicit high-impact headline signals.
    df["category_relevance_score"] = df.apply(
        lambda row: min(
            4,
            calculate_category_scores(
                row["title"], row["description"]
            ).get(row["category"], 0),
        ),
        axis=1,
    )

    # -----------------------------------------------------
    # RECENCY
    # -----------------------------------------------------

    df["recency_score"] = (
        df["published"].apply(
            calculate_recency_score
        )
    )

    df["impact_score"] = df["title"].apply(calculate_impact_score)

    # -----------------------------------------------------
    # OVERALL RANKING
    # -----------------------------------------------------

    df["rank_score"] = (
        df.apply(
            calculate_rank_score,
            axis=1
        )
    )

    df["top_rank_score"] = df.apply(
        calculate_top_rank_score,
        axis=1,
    )

    # -----------------------------------------------------
    # FINANCE FLAG
    # -----------------------------------------------------

    df["is_finance"] = (
        df["finance_score"] >= 1
    )

    # -----------------------------------------------------
    # SORT ARTICLES
    # -----------------------------------------------------

    df = df.sort_values(
        by=[
            "rank_score",
            "published"
        ],
        ascending=[
            False,
            False
        ],
        na_position="last"
    )

    return df.reset_index(
        drop=True
    )
