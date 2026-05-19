"""
run_pipeline.py
Master pipeline script — orchestrates the full fetch → preprocess → analyse → store flow.
This is what Cron calls daily.
Usage: python scripts/run_pipeline.py
"""

import sys
import logging
import logging.handlers
from pathlib import Path
from datetime import datetime, date

# Add project root to path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

from pipeline.fetcher      import fetch_headlines
from pipeline.preprocessor import preprocess
from pipeline.analyser     import analyse
from pipeline.database     import (
    init_db,
    insert_headline,
    insert_or_update_daily_aggregate
)


# ─── Logging Setup ────────────────────────────────────────────────────────────

def setup_logging():
    """
    Configures logging to both the console and a rotating log file.
    Rotates at 5MB, keeps last 3 backups.
    """
    log_path = BASE_DIR / "logs" / "pipeline.log"

    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    # Console handler — so you see output when running manually
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(levelname)s — %(message)s"))

    # Rotating file handler — for automated Cron runs
    file_handler = logging.handlers.RotatingFileHandler(
        log_path, maxBytes=5 * 1024 * 1024, backupCount=3
    )
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    ))

    logger.addHandler(console)
    logger.addHandler(file_handler)

    return logging.getLogger(__name__)


# ─── Main Pipeline ────────────────────────────────────────────────────────────

def run():
    """
    Runs the full pipeline in sequence:
      1. Fetch headlines from NewsAPI
      2. Preprocess (clean text)
      3. Analyse (VADER sentiment scoring)
      4. Store headlines in database
      5. Store daily aggregate in database
    """
    logger = setup_logging()
    start_time = datetime.now()

    logger.info("=" * 60)
    logger.info("Pipeline started at %s", start_time.strftime("%Y-%m-%d %H:%M:%S"))
    logger.info("=" * 60)

    # Step 1 — Ensure database exists
    init_db()

    # Step 2 — Fetch
    logger.info("STEP 1: Fetching headlines...")
    headlines = fetch_headlines()

    if not headlines:
        logger.warning("No headlines fetched. Exiting pipeline.")
        return

    logger.info("Fetched %d headlines", len(headlines))

    # Step 3 — Preprocess
    logger.info("STEP 2: Preprocessing...")
    processed = preprocess(headlines)
    logger.info("%d headlines passed preprocessing", len(processed))

    # Step 4 — Analyse
    logger.info("STEP 3: Analysing sentiment...")
    scored, daily_aggregate = analyse(processed)
    logger.info("%d headlines analysed", len(scored))

    # Step 5 — Store headlines
    logger.info("STEP 4: Storing headlines in database...")
    inserted = 0
    skipped  = 0

    for headline in scored:
        was_inserted = insert_headline(headline)
        if was_inserted:
            inserted += 1
        else:
            skipped += 1

    logger.info(
        "Database write complete — %d inserted, %d skipped (duplicates)",
        inserted, skipped
    )

    # Step 6 — Store daily aggregate
    logger.info("STEP 5: Storing daily aggregate...")
    today = date.today().isoformat()
    insert_or_update_daily_aggregate(today, daily_aggregate)

    logger.info(
        "Daily aggregate saved — %s | compound: %.4f | +%d -%d ~%d",
        daily_aggregate["sentiment_label"],
        daily_aggregate["average_compound"],
        daily_aggregate["positive_count"],
        daily_aggregate["negative_count"],
        daily_aggregate["neutral_count"],
    )

    # Done
    duration = (datetime.now() - start_time).total_seconds()
    logger.info("=" * 60)
    logger.info("Pipeline complete in %.2f seconds", duration)
    logger.info("=" * 60)


if __name__ == "__main__":
    run()