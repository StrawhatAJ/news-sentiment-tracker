"""
database.py
Handles all database operations for the News Sentiment Tracker.
Creates and manages the SQLite database, headlines table, and daily_aggregates table.
"""

import sqlite3
import logging
from pathlib import Path
from datetime import datetime

# ─── Path Setup ───
# Build the path relative to this file so it works on any machine
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "sentiment.db"

logger = logging.getLogger(__name__)

# ─── Connection ───

def get_connection():
    """
    Creates and returns a connection to the SQLite database.
    Uses row_factory so rows behave like dictionaries (access by column name).
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ─── Table Initialisation ───

def init_db():
    """
    Creates the database tables if they don't already exist.
    Safe to run multiple times — uses CREATE TABLE IF NOT EXISTS.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Headlines table — one row per article
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS headlines (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            title           TEXT NOT NULL,
            description     TEXT,
            source          TEXT,
            url             TEXT UNIQUE,
            published_at    DATETIME,
            fetched_at      DATETIME,
            cleaned_text    TEXT,
            positive_score  REAL,
            negative_score  REAL,
            neutral_score   REAL,
            compound_score  REAL,
            sentiment_label TEXT
        )
    """)

    # Daily aggregates table — one row per day
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_aggregates (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            date             DATE UNIQUE,
            average_compound REAL,
            sentiment_label  TEXT,
            positive_count   INTEGER,
            negative_count   INTEGER,
            neutral_count    INTEGER,
            total_headlines  INTEGER,
            created_at       DATETIME
        )
    """)

    conn.commit()
    conn.close()
    logger.info("Database initialised successfully at %s", DB_PATH)


# ─── Write Operations ───

def insert_headline(record: dict) -> bool:
    """
    Inserts a single headline record into the database.
    Skips silently if the URL already exists (deduplication).

    Args:
        record: Dictionary containing all headline fields.

    Returns:
        True if inserted, False if skipped (duplicate URL).
    """
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO headlines (
                title, description, source, url, published_at,
                fetched_at, cleaned_text, positive_score, negative_score,
                neutral_score, compound_score, sentiment_label
            ) VALUES (
                :title, :description, :source, :url, :published_at,
                :fetched_at, :cleaned_text, :positive_score, :negative_score,
                :neutral_score, :compound_score, :sentiment_label
            )
        """, record)
        conn.commit()
        return True

    except sqlite3.IntegrityError:
        # URL already exists — this is expected behaviour, not an error
        return False

    finally:
        conn.close()


def insert_or_update_daily_aggregate(date: str, data: dict) -> None:
    """
    Inserts or updates the daily aggregate for a given date.
    Uses INSERT OR REPLACE so running the pipeline twice on the same day
    updates the record rather than throwing an error.

    Args:
        date: Date string in YYYY-MM-DD format.
        data: Dictionary containing aggregate fields.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR REPLACE INTO daily_aggregates (
            date, average_compound, sentiment_label,
            positive_count, negative_count, neutral_count,
            total_headlines, created_at
        ) VALUES (
            :date, :average_compound, :sentiment_label,
            :positive_count, :negative_count, :neutral_count,
            :total_headlines, :created_at
        )
    """, {"date": date, **data, "created_at": datetime.now().isoformat()})

    conn.commit()
    conn.close()


# ─── Read Operations ───

def get_headlines(date: str = None, sentiment: str = None, limit: int = 20, offset: int = 0) -> list:
    """
    Retrieves headlines from the database with optional filters.

    Args:
        date:      Filter by date (YYYY-MM-DD). None returns all dates.
        sentiment: Filter by label (POSITIVE/NEGATIVE/NEUTRAL). None returns all.
        limit:     Maximum number of rows to return. Default 20.
        offset:    Number of rows to skip (for pagination). Default 0.

    Returns:
        List of dictionaries, one per headline.
    """
    conn = get_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM headlines WHERE 1=1"
    params = []

    if date:
        query += " AND DATE(published_at) = ?"
        params.append(date)

    if sentiment:
        query += " AND sentiment_label = ?"
        params.append(sentiment.upper())

    query += " ORDER BY published_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_daily_aggregates(days: int = 30) -> list:
    """
    Retrieves the last N days of daily aggregate records.

    Args:
        days: Number of days to retrieve. Default 30.

    Returns:
        List of dictionaries, one per day, ordered oldest to newest.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM daily_aggregates
        ORDER BY date DESC
        LIMIT ?
    """, (days,))

    rows = cursor.fetchall()
    conn.close()

    # Reverse so the chart shows oldest → newest left to right
    return [dict(row) for row in reversed(rows)]


def get_summary_stats() -> dict:
    """
    Returns overall statistics across all data in the database.

    Returns:
        Dictionary with total counts and overall sentiment breakdown.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            COUNT(*)                                        AS total_headlines,
            ROUND(AVG(compound_score), 4)                  AS average_compound,
            SUM(CASE WHEN sentiment_label = 'POSITIVE' THEN 1 ELSE 0 END) AS positive_count,
            SUM(CASE WHEN sentiment_label = 'NEGATIVE' THEN 1 ELSE 0 END) AS negative_count,
            SUM(CASE WHEN sentiment_label = 'NEUTRAL'  THEN 1 ELSE 0 END) AS neutral_count,
            MIN(DATE(published_at))                         AS earliest_date,
            MAX(DATE(published_at))                         AS latest_date
        FROM headlines
    """)

    row = cursor.fetchone()
    conn.close()

    return dict(row) if row else {}