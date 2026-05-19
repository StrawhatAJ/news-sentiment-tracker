"""
preprocessor.py
Cleans and prepares raw headline text for sentiment analysis.
Combines title and description, strips noise, and filters out headlines
that are too short to analyse meaningfully.
"""

import re
import logging

logger = logging.getLogger(__name__)


# ─── Main Preprocess Function ─────────────────────────────────────────────────

def preprocess(headlines: list) -> list:
    """
    Cleans a list of raw headline dictionaries.
    Adds a 'cleaned_text' field to each record.
    Filters out records that are too short after cleaning.

    Args:
        headlines: List of raw headline dicts from the fetcher.

    Returns:
        List of headline dicts with 'cleaned_text' added.
        Short/empty headlines are excluded.
    """
    processed = []
    skipped   = 0

    for headline in headlines:
        cleaned = _clean_text(headline["title"], headline["description"])

        if cleaned is None:
            skipped += 1
            continue

        headline["cleaned_text"] = cleaned
        processed.append(headline)

    logger.info(
        "Preprocessing complete — %d passed, %d skipped (too short)",
        len(processed), skipped
    )
    return processed


# ─── Text Cleaner ─────────────────────────────────────────────────────────────

def _clean_text(title: str, description: str = "") -> str | None:
    """
    Combines title and description, then cleans the result.
    Returns None if the cleaned text is too short to be meaningful.

    Args:
        title:       The headline title.
        description: The article snippet (optional).

    Returns:
        Cleaned text string, or None if too short.
    """
    # Combine title and description for richer sentiment signal
    if description and description.strip():
        combined = f"{title}. {description}"
    else:
        combined = title

    # Remove URLs
    combined = re.sub(r"http\S+|www\.\S+", "", combined)

    # Remove special characters but keep apostrophes and hyphens
    combined = re.sub(r"[^a-zA-Z0-9\s'\-\.]", "", combined)

    # Collapse multiple spaces into one
    combined = re.sub(r"\s+", " ", combined)

    # Strip leading and trailing whitespace
    combined = combined.strip()

    # Filter out headlines shorter than 5 words
    if len(combined.split()) < 5:
        logger.debug("Skipping short headline: '%s'", combined)
        return None

    return combined