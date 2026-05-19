"""
fetcher.py
Fetches news headlines from NewsAPI.
Handles API communication, error handling, and returns raw headline records.
"""

import requests
import logging
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv()

logger = logging.getLogger(__name__)

NEWS_API_KEY = os.getenv("NEWS_API_KEY")
NEWS_API_URL = "https://newsapi.org/v2/everything"

# ─── Search Queries ───────────────────────────────────────────────────────────
# These are the topics we care about — tech and AI news
SEARCH_QUERIES = [
    "artificial intelligence",
    "machine learning",
    "AI startup",
    "technology india",
]


# ─── Main Fetch Function ──────────────────────────────────────────────────────

def fetch_headlines() -> list:
    """
    Fetches headlines from NewsAPI across all search queries.
    Deduplicates by URL before returning.

    Returns:
        List of raw headline dictionaries ready for preprocessing.
    """
    if not NEWS_API_KEY:
        logger.error("NEWS_API_KEY not found in environment variables.")
        return []

    all_headlines = []
    seen_urls = set()

    for query in SEARCH_QUERIES:
        logger.info("Fetching headlines for query: '%s'", query)

        headlines = _fetch_query(query)

        for headline in headlines:
            url = headline.get("url")

            # Skip if we've already seen this URL in this fetch session
            if url in seen_urls:
                continue

            seen_urls.add(url)
            all_headlines.append(headline)

    logger.info("Fetched %d unique headlines across all queries", len(all_headlines))
    return all_headlines


# ─── Single Query Fetch ───────────────────────────────────────────────────────

def _fetch_query(query: str) -> list:
    """
    Fetches headlines for a single search query from NewsAPI.

    Args:
        query: The search term to query NewsAPI with.

    Returns:
        List of raw article dictionaries from the API response.
        Returns empty list on any error.
    """
    params = {
        "q":        query,
        "language": "en",
        "sortBy":   "publishedAt",
        "pageSize": 25,          # 25 per query × 4 queries = up to 100 total
        "apiKey":   NEWS_API_KEY,
    }

    try:
        response = requests.get(NEWS_API_URL, params=params, timeout=10)
        response.raise_for_status()

        data = response.json()

        if data.get("status") != "ok":
            logger.warning("NewsAPI returned non-ok status for query '%s': %s", query, data.get("message"))
            return []

        articles = data.get("articles", [])
        logger.info("Query '%s' returned %d articles", query, len(articles))

        return _parse_articles(articles)

    except requests.exceptions.ConnectionError:
        logger.error("Connection error — NewsAPI unreachable for query '%s'", query)
        return []

    except requests.exceptions.Timeout:
        logger.error("Request timed out for query '%s'", query)
        return []

    except requests.exceptions.HTTPError as e:
        logger.error("HTTP error for query '%s': %s", query, str(e))
        return []

    except Exception as e:
        logger.error("Unexpected error fetching query '%s': %s", query, str(e))
        return []


# ─── Article Parser ───────────────────────────────────────────────────────────

def _parse_articles(articles: list) -> list:
    """
    Extracts and normalises the fields we need from raw API article objects.
    Skips articles with no title or URL.

    Args:
        articles: Raw article list from NewsAPI response.

    Returns:
        List of cleaned, normalised headline dictionaries.
    """
    parsed = []

    for article in articles:
        title = article.get("title", "").strip()
        url   = article.get("url", "").strip()

        # Skip articles missing essential fields
        if not title or not url:
            continue

        # Skip NewsAPI's placeholder removed articles
        if title == "[Removed]":
            continue

        parsed.append({
            "title":        title,
            "description":  article.get("description") or "",
            "source":       article.get("source", {}).get("name", "Unknown"),
            "url":          url,
            "published_at": article.get("publishedAt", datetime.now().isoformat()),
            "fetched_at":   datetime.now().isoformat(),
        })

    return parsed