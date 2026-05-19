"""
init_db.py
Run this once before anything else to create the database and tables.
Usage: python scripts/init_db.py
"""

import sys
from pathlib import Path

# Add project root to path so pipeline module is importable
sys.path.append(str(Path(__file__).resolve().parent.parent))

from pipeline.database import init_db

if __name__ == "__main__":
    print("Initialising database...")
    init_db()
    print("Done. Database created at data/sentiment.db")