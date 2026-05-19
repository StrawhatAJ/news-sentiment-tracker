"""
app.py
Flask application — serves the dashboard and REST API endpoints.
"""

import sys
import logging
from pathlib import Path
from datetime import datetime
from flask import Flask, render_template, jsonify, request, abort
from dotenv import load_dotenv
import os

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

load_dotenv(BASE_DIR / ".env")

from pipeline.database import (
    get_headlines,
    get_daily_aggregates,
    get_summary_stats
)

logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY")


# ─── Helper ───────────────────────────────────────────────────────────────────

def success_response(data, count=None):
    """Wraps data in a consistent API response envelope."""
    return jsonify({
        "status": "success",
        "data": data,
        "meta": {
            "count": count if count is not None else (len(data) if isinstance(data, list) else 1),
            "timestamp": datetime.now().isoformat()
        }
    })


# ─── Dashboard Route ──────────────────────────────────────────────────────────

@app.route("/")
def dashboard():
    """Serves the main dashboard HTML page."""
    return render_template("dashboard.html")


# ─── Health Check ─────────────────────────────────────────────────────────────

@app.route("/health")
def health():
    """Simple health check endpoint."""
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})


# ─── API: Headlines ───────────────────────────────────────────────────────────

@app.route("/api/headlines")
def api_headlines():
    """
    Returns paginated headlines with optional filters.
    Query params: date (YYYY-MM-DD), sentiment, limit (max 100), offset
    """
    date      = request.args.get("date")
    sentiment = request.args.get("sentiment")
    limit     = min(int(request.args.get("limit", 20)), 100)
    offset    = int(request.args.get("offset", 0))

    headlines = get_headlines(
        date=date,
        sentiment=sentiment,
        limit=limit,
        offset=offset
    )

    return success_response(headlines)


# ─── API: Daily Aggregates ────────────────────────────────────────────────────

@app.route("/api/aggregates")
def api_aggregates():
    """
    Returns daily aggregate sentiment data.
    Query params: days (default 30)
    """
    days       = int(request.args.get("days", 30))
    aggregates = get_daily_aggregates(days=days)
    return success_response(aggregates)


# ─── API: Summary Stats ───────────────────────────────────────────────────────

@app.route("/api/summary")
def api_summary():
    """Returns overall statistics across all stored data."""
    stats = get_summary_stats()
    return success_response(stats, count=1)


# ─── API: Manual Pipeline Trigger ─────────────────────────────────────────────

@app.route("/api/run-pipeline", methods=["POST"])
def api_run_pipeline():
    """
    Manually triggers the pipeline.
    Requires X-API-Key header matching PIPELINE_API_KEY in .env
    """
    api_key      = request.headers.get("X-API-Key")
    expected_key = os.getenv("PIPELINE_API_KEY")

    if not api_key or api_key != expected_key:
        abort(401)

    # Run pipeline in a background thread so the request doesn't time out
    import threading
    from scripts.run_pipeline import run
    thread = threading.Thread(target=run)
    thread.daemon = True
    thread.start()

    return success_response({"message": "Pipeline triggered successfully"}, count=1)


# ─── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    debug = os.getenv("DEBUG", "False") == "True"
    app.run(debug=debug, port=5000)