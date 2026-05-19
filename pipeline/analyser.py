"""
analyser.py
Runs VADER sentiment analysis on preprocessed headlines.
Produces per-headline scores and a daily aggregate summary.
"""

import logging
from datetime import date
from nltk.sentiment.vader import SentimentIntensityAnalyzer

logger = logging.getLogger(__name__)

# Initialise VADER once at module level — no need to recreate it per headline
analyser = SentimentIntensityAnalyzer()


# ─── Main Analyse Function ────────────────────────────────────────────────────

def analyse(headlines: list) -> tuple[list, dict]:
    """
    Scores each headline and computes a daily aggregate.

    Args:
        headlines: List of preprocessed headline dicts with 'cleaned_text'.

    Returns:
        Tuple of:
          - scored_headlines: Same list with sentiment scores added
          - daily_aggregate:  Dict summarising the day's overall sentiment
    """
    if not headlines:
        logger.warning("No headlines to analyse.")
        return [], {}

    scored = []

    for headline in headlines:
        scores = _score_headline(headline["cleaned_text"])
        headline.update(scores)
        scored.append(headline)

    daily_aggregate = _compute_daily_aggregate(scored)

    logger.info(
        "Analysis complete — %d headlines | Daily sentiment: %s (compound: %.4f)",
        len(scored),
        daily_aggregate["sentiment_label"],
        daily_aggregate["average_compound"]
    )

    return scored, daily_aggregate


# ─── Single Headline Scorer ───────────────────────────────────────────────────

def _score_headline(text: str) -> dict:
    """
    Runs VADER on a single piece of text and returns scores + label.

    VADER produces 4 scores:
      - pos, neg, neu: proportion of text that is positive/negative/neutral (sum to 1)
      - compound: normalised overall score from -1 (most negative) to +1 (most positive)

    Label thresholds (standard VADER recommendations):
      compound >= 0.05  → POSITIVE
      compound <= -0.05 → NEGATIVE
      everything else   → NEUTRAL

    Args:
        text: Cleaned headline text.

    Returns:
        Dict with positive_score, negative_score, neutral_score,
        compound_score, and sentiment_label.
    """
    scores = analyser.polarity_scores(text)

    compound = scores["compound"]

    if compound >= 0.05:
        label = "POSITIVE"
    elif compound <= -0.05:
        label = "NEGATIVE"
    else:
        label = "NEUTRAL"

    return {
        "positive_score":  round(scores["pos"], 4),
        "negative_score":  round(scores["neg"], 4),
        "neutral_score":   round(scores["neu"], 4),
        "compound_score":  round(compound, 4),
        "sentiment_label": label,
    }


# ─── Daily Aggregate ──────────────────────────────────────────────────────────

def _compute_daily_aggregate(scored_headlines: list) -> dict:
    """
    Computes overall sentiment statistics across all scored headlines.

    Args:
        scored_headlines: List of headlines with sentiment scores attached.

    Returns:
        Dict with average compound score, label, and per-label counts.
    """
    compounds = [h["compound_score"] for h in scored_headlines]
    average   = round(sum(compounds) / len(compounds), 4)

    positive_count = sum(1 for h in scored_headlines if h["sentiment_label"] == "POSITIVE")
    negative_count = sum(1 for h in scored_headlines if h["sentiment_label"] == "NEGATIVE")
    neutral_count  = sum(1 for h in scored_headlines if h["sentiment_label"] == "NEUTRAL")

    if average >= 0.05:
        label = "POSITIVE"
    elif average <= -0.05:
        label = "NEGATIVE"
    else:
        label = "NEUTRAL"

    return {
        "average_compound": average,
        "sentiment_label":  label,
        "positive_count":   positive_count,
        "negative_count":   negative_count,
        "neutral_count":    neutral_count,
        "total_headlines":  len(scored_headlines),
    }