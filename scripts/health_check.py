"""
health_check.py
Logs a heartbeat message to confirm the scheduler is alive.
Run by scheduler.py every hour.
"""

import sys
import logging
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

logging.basicConfig(
    filename=BASE_DIR / "logs" / "scheduler.log",
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)

if __name__ == "__main__":
    logger.info("Heartbeat OK — scheduler is alive at %s", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print(f"Heartbeat OK at {datetime.now().strftime('%H:%M:%S')}")