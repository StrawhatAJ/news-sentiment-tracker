# 📰 News Sentiment Tracker

An automated NLP pipeline that fetches AI and tech news headlines daily, runs VADER sentiment analysis on each headline, stores the results in a database, and serves a live dashboard showing daily sentiment trends.

![Dashboard](assets/dashboard.png)

---

## How It Works

```
NewsAPI → Fetcher → Preprocessor → VADER Analyser → SQLite
                                                        ↓
                         scheduler.py (cron.yml) → runs daily at 6AM
                                                        ↓
                                       Flask REST API → Dashboard
```

1. **Scheduler** reads `cron.yml` and triggers the pipeline daily at 6:00 AM
2. **Fetcher** calls NewsAPI across four AI/tech search queries, deduplicates by URL
3. **Preprocessor** cleans and combines headline title and description into a single text field
4. **Analyser** runs VADER on each headline, producing positive, negative, neutral, and compound scores
5. **Database** stores each scored headline and a daily aggregate summary in SQLite
6. **Flask API** serves the stored data via REST endpoints
7. **Dashboard** visualises trends, distribution, and individual headlines with client-side filtering

---

## Features

- Fully automated daily pipeline with no manual intervention after setup
- VADER NLP sentiment scoring — optimised for short news-style text
- Deduplication by URL prevents the same article being scored twice
- REST API with pagination, date filtering, and sentiment filtering
- 30-day sentiment trend line chart
- Overall sentiment distribution doughnut chart
- Live headlines table with client-side Positive / Negative / Neutral filters
- Auto-refreshes every 30 minutes without a full page reload
- Rotating log files for both the pipeline and scheduler
- Nginx reverse proxy config included for production deployment
- YAML-driven scheduler — change timing without touching code

---

## Tech Stack

| Layer | Technology |
|---|---|
| NLP / ML | VADER (nltk), vaderSentiment |
| Data | pandas, SQLite |
| Backend | Flask, Flask REST API |
| Scheduling | schedule, PyYAML (cron.yml) |
| HTTP | requests (NewsAPI) |
| Infrastructure | Nginx (reverse proxy config) |
| Frontend | HTML, CSS, JavaScript, Chart.js |

---

## Why VADER?

VADER (Valence Aware Dictionary and sEntiment Reasoner) is specifically designed for short, social-media and news-style text. Unlike transformer-based models, it requires no training data, no GPU, and produces results in milliseconds — making it the correct choice for a high-throughput headline pipeline running on a schedule. The compound score (ranging from -1 to +1) provides a single, interpretable sentiment signal per headline.

---

## Project Structure

```
news-sentiment-tracker/
├── pipeline/
│   ├── fetcher.py          ← Calls NewsAPI, deduplicates, returns raw headlines
│   ├── preprocessor.py     ← Cleans and combines title + description
│   ├── analyser.py         ← VADER sentiment scoring + daily aggregation
│   └── database.py         ← All SQLite read/write operations
├── app/
│   ├── app.py              ← Flask app and REST API routes
│   ├── templates/
│   │   └── dashboard.html  ← Jinja2 dashboard template
│   └── static/
│       ├── css/style.css
│       └── js/dashboard.js ← Chart.js + API calls + client-side filtering
├── scripts/
│   ├── run_pipeline.py     ← Pipeline entry point (called by scheduler)
│   ├── init_db.py          ← One-time database initialisation
│   ├── health_check.py     ← Hourly heartbeat logger
│   └── manual_run.py       ← Run pipeline immediately for testing
├── nginx/
│   └── news_sentiment.conf ← Nginx reverse proxy config
├── assets/
│   ├── dashboard.png
│   └── dashboard_detail.png
├── cron.yml                ← Defines job schedule declaratively
├── scheduler.py            ← Reads cron.yml, runs jobs on schedule
├── .env.example            ← Environment variable template
└── requirements.txt
```

---

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Dashboard (HTML) |
| `/api/headlines` | GET | Paginated headlines with optional filters |
| `/api/aggregates` | GET | Daily aggregate sentiment data |
| `/api/summary` | GET | Overall statistics across all data |
| `/api/run-pipeline` | POST | Manually trigger pipeline (requires API key) |
| `/health` | GET | Health check — returns `{"status": "ok"}` |

**Query parameters for `/api/headlines`:**
- `date` — filter by date (YYYY-MM-DD)
- `sentiment` — filter by label (POSITIVE / NEGATIVE / NEUTRAL)
- `limit` — number of results, max 100 (default: 20)
- `offset` — for pagination (default: 0)

---

## Dashboard

![Dashboard Detail](assets/dashboard_detail.png)

---

## Setup

### Prerequisites
- Python 3.10+
- A free NewsAPI key from [newsapi.org](https://newsapi.org)

### Installation

```bash
# Clone the repository
git clone https://github.com/StrawhatAJ/news-sentiment-tracker.git
cd news-sentiment-tracker

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate        # Mac/Linux
venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt

# Download VADER lexicon
python -c "import nltk; nltk.download('vader_lexicon')"
```

### Configuration

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

```
NEWS_API_KEY=your_newsapi_key_here
FLASK_SECRET_KEY=your_flask_secret_key_here
DEBUG=False
PIPELINE_API_KEY=your_pipeline_trigger_key_here
LOG_LEVEL=INFO
```

Generate a secure Flask secret key with:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### Initialise the Database

```bash
python scripts/init_db.py
```

### Run the Pipeline Manually

```bash
python scripts/run_pipeline.py
```

### Start the Dashboard

```bash
python app/app.py
```

Visit `http://127.0.0.1:5000`

### Start the Scheduler

```bash
# Normal mode — runs jobs on schedule
python scheduler.py

# Run all jobs immediately, then start schedule
python scheduler.py --run-now
```

The scheduler reads `cron.yml` and runs the pipeline daily at 6:00 AM. Edit `cron.yml` to change the schedule without touching any Python code.

---

## Scheduling (`cron.yml`)

```yaml
jobs:
  - name: daily_sentiment_pipeline
    description: Fetches news headlines and runs VADER sentiment analysis
    schedule:
      type: daily
      time: "06:00"
    script: scripts/run_pipeline.py
    enabled: true

  - name: hourly_health_check
    description: Logs a heartbeat so we know the scheduler is alive
    schedule:
      type: interval
      every: 60
    script: scripts/health_check.py
    enabled: true
```

---

## Nginx (Production)

For production deployment, copy `nginx/news_sentiment.conf` to your Nginx sites directory. The config proxies port 80 to the Flask app running on port 5000 and blocks direct access to `data/` and `logs/`.

```bash
# Linux deployment
sudo cp nginx/news_sentiment.conf /etc/nginx/sites-available/news-sentiment-tracker
sudo ln -s /etc/nginx/sites-available/news-sentiment-tracker /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

---

## Database Schema

**`headlines` table** — one row per article

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER | Auto-increment primary key |
| `title` | TEXT | Original headline title |
| `description` | TEXT | Article snippet |
| `source` | TEXT | News source name |
| `url` | TEXT UNIQUE | Used for deduplication |
| `published_at` | DATETIME | Article publication time |
| `cleaned_text` | TEXT | Preprocessed text used for VADER |
| `compound_score` | REAL | VADER compound score (-1 to +1) |
| `sentiment_label` | TEXT | POSITIVE / NEGATIVE / NEUTRAL |

**`daily_aggregates` table** — one row per day

| Column | Type | Description |
|---|---|---|
| `date` | DATE UNIQUE | The date this aggregate covers |
| `average_compound` | REAL | Mean compound score for the day |
| `sentiment_label` | TEXT | Overall label for the day |
| `positive_count` | INTEGER | Positive headline count |
| `negative_count` | INTEGER | Negative headline count |
| `neutral_count` | INTEGER | Neutral headline count |
| `total_headlines` | INTEGER | Total headlines analysed |