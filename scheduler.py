"""
scheduler.py
Reads cron.yml and runs configured jobs on their defined schedules.
This is the long-running process that replaces Windows Task Scheduler.

Usage:
    python scheduler.py              # Run normally
    python scheduler.py --run-now   # Run all enabled jobs immediately, then start schedule

How it works:
    - Reads cron.yml at startup
    - Registers each enabled job with the 'schedule' library
    - Loops forever, checking every 30 seconds if any job is due
    - Each job runs its script in a subprocess so a script failure
      never crashes the scheduler itself
"""

import sys
import yaml
import schedule
import time
import logging
import logging.handlers
import subprocess
import argparse
from pathlib import Path
from datetime import datetime

# ─── Setup ────────────────────────────────────────────────────────────────────

BASE_DIR   = Path(__file__).resolve().parent
CONFIG     = BASE_DIR / "cron.yml"
LOG_PATH   = BASE_DIR / "logs" / "scheduler.log"


def setup_logging() -> logging.Logger:
    """
    Configures logging to both console and a rotating log file.
    Scheduler gets its own log file separate from the pipeline log.
    """
    logger = logging.getLogger("scheduler")
    logger.setLevel(logging.INFO)

    # Console
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(levelname)s — %(message)s"))

    # Rotating file
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_PATH, maxBytes=5 * 1024 * 1024, backupCount=3
    )
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    ))

    logger.addHandler(console)
    logger.addHandler(file_handler)
    return logger


# ─── Config Loader ────────────────────────────────────────────────────────────

def load_config() -> list:
    """
    Reads cron.yml and returns the list of job definitions.
    Exits if the file is missing or malformed.

    Returns:
        List of job dicts from the yml file.
    """
    if not CONFIG.exists():
        print(f"ERROR: cron.yml not found at {CONFIG}")
        sys.exit(1)

    with open(CONFIG, "r") as f:
        try:
            config = yaml.safe_load(f)
            return config.get("jobs", [])
        except yaml.YAMLError as e:
            print(f"ERROR: Failed to parse cron.yml — {e}")
            sys.exit(1)


# ─── Job Runner ───────────────────────────────────────────────────────────────

def run_job(job: dict, logger: logging.Logger) -> None:
    """
    Executes a single job by running its script as a subprocess.
    Runs in a subprocess so any crash in the script doesn't kill the scheduler.

    Args:
        job:    Job definition dict from cron.yml.
        logger: Scheduler logger instance.
    """
    name   = job["name"]
    script = BASE_DIR / job["script"]

    if not script.exists():
        logger.error("Job '%s' — script not found: %s", name, script)
        return

    logger.info("Starting job: '%s'", name)
    start = datetime.now()

    try:
        result = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
            timeout=300        # 5-minute timeout — pipeline should never take longer
        )

        duration = (datetime.now() - start).total_seconds()

        if result.returncode == 0:
            logger.info(
                "Job '%s' completed successfully in %.2fs",
                name, duration
            )
        else:
            logger.error(
                "Job '%s' failed (exit code %d) in %.2fs\nSTDERR: %s",
                name, result.returncode, duration, result.stderr.strip()
            )

    except subprocess.TimeoutExpired:
        logger.error("Job '%s' timed out after 300 seconds", name)

    except Exception as e:
        logger.error("Job '%s' raised unexpected error: %s", name, str(e))


# ─── Schedule Registration ────────────────────────────────────────────────────

def register_jobs(jobs: list, logger: logging.Logger) -> None:
    """
    Registers each enabled job with the schedule library based on its yml config.

    Supported schedule types:
        daily    — runs once per day at a specified time (HH:MM)
        interval — runs every N minutes

    Args:
        jobs:   List of job dicts from cron.yml.
        logger: Scheduler logger instance.
    """
    for job in jobs:
        if not job.get("enabled", True):
            logger.info("Skipping disabled job: '%s'", job["name"])
            continue

        schedule_config = job.get("schedule", {})
        schedule_type   = schedule_config.get("type")

        # Wrap run_job in a lambda to capture the current job in the loop
        def make_runner(j):
            return lambda: run_job(j, logger)

        if schedule_type == "daily":
            run_at = schedule_config.get("time", "06:00")
            schedule.every().day.at(run_at).do(make_runner(job))
            logger.info(
                "Registered daily job '%s' at %s",
                job["name"], run_at
            )

        elif schedule_type == "interval":
            every_minutes = schedule_config.get("every", 60)
            schedule.every(every_minutes).minutes.do(make_runner(job))
            logger.info(
                "Registered interval job '%s' every %d minutes",
                job["name"], every_minutes
            )

        else:
            logger.warning(
                "Unknown schedule type '%s' for job '%s' — skipping",
                schedule_type, job["name"]
            )


# ─── Entry Point ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="News Sentiment Tracker Scheduler")
    parser.add_argument(
        "--run-now",
        action="store_true",
        help="Run all enabled jobs immediately before starting the schedule loop"
    )
    args = parser.parse_args()

    logger = setup_logging()

    logger.info("=" * 60)
    logger.info("Scheduler starting at %s", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    logger.info("Config: %s", CONFIG)
    logger.info("=" * 60)

    jobs = load_config()
    logger.info("Loaded %d job(s) from cron.yml", len(jobs))

    register_jobs(jobs, logger)

    # Optional: run all jobs immediately on startup
    if args.run_now:
        logger.info("--run-now flag set — running all enabled jobs immediately")
        for job in jobs:
            if job.get("enabled", True):
                run_job(job, logger)

    logger.info("Scheduler running. Press Ctrl+C to stop.")

    # Main loop — checks every 30 seconds if any job is due
    try:
        while True:
            schedule.run_pending()
            time.sleep(30)

    except KeyboardInterrupt:
        logger.info("Scheduler stopped by user.")
        print("\nScheduler stopped.")


if __name__ == "__main__":
    main()