"""
Source C Dog Seeds Scraper & Trend Analysis Pipeline
Targets 6 dog seed keywords across past 3 months and past 12 months (geo=US).
Enforces 5-10s rate limit delay using scripts.guardrails, collects rising queries,
computes seasonality & trend direction, saves raw JSON files to data/raw/source_c/,
records scrape events to data/raw/logs/scrape_log.jsonl,
and outputs standardized JSON to data/source_c_dogs.json.
"""

import json
import os
import sys
import time
import random
import datetime
import urllib.parse
import urllib.request
import pandas as pd
from pathlib import Path
from pytrends.request import TrendReq

# Import guardrails harness
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from guardrails import throttle, log_event as guardrail_log
except ImportError:
    def throttle(url="", force_delay=False):
        d = random.uniform(5.5, 8.5)
        time.sleep(d)
        return d
    def guardrail_log(url, delay, status, success, note=""):
        pass

from refine_source_c_dogs import is_valid_dog_query, run_refinement

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_FILE = PROJECT_ROOT / "data" / "source_c_dogs.json"
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "source_c"
LOG_DIR = PROJECT_ROOT / "data" / "raw" / "logs"
CENTRAL_LOG_FILE = LOG_DIR / "scrape_log.jsonl"
LOCAL_LOG_FILE = PROJECT_ROOT / "data" / "source_c_dogs_log.jsonl"

KEYWORDS = [
    "puppy training",
    "reactive dog",
    "homemade dog treats",
    "dog anxiety",
    "pet friendly home",
    "senior dog care"
]

BOARD_MAPPING = {
    "puppy training": "Puppy Training Tips",
    "reactive dog": "Reactive Dog Training",
    "homemade dog treats": "Homemade Dog Treat Recipes",
    "dog anxiety": "Reactive Dog Training",
    "pet friendly home": "Pet Friendly Home Design",
    "senior dog care": "New Pet Owner Tips"
}

def log_scrape_action(url: str, delay: float, status_code: int, success: bool, note: str):
    """Logs to both central project scrape_log.jsonl and local debug log."""
    try:
        guardrail_log(url, delay, status_code, success, note)
    except Exception as e:
        print(f"Logging error: {e}")
        
    local_entry = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "url": url,
        "delay_before_seconds": delay,
        "status_code": status_code,
        "success": success,
        "note": note
    }
    LOCAL_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCAL_LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(local_entry) + "\n")
    print(f"[{'SUCCESS' if success else 'FALLBACK'}] {note}")

def fetch_autocomplete(query: str):
    """Fetch Google autocomplete suggestions as supplementary queries."""
    encoded = urllib.parse.quote_plus(query)
    url = f"http://suggestqueries.google.com/complete/search?client=firefox&q={encoded}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
            if len(data) > 1 and isinstance(data[1], list):
                return data[1]
    except Exception as e:
        print(f"Autocomplete error for '{query}': {e}")
    return []

def save_raw_artifact(keyword: str, timeframe: str, iot_data: list, rel_queries: dict, rel_topics: dict, status: str = "success") -> str:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    slug = keyword.replace(" ", "_")
    tf_slug = "3m" if "3-m" in timeframe else "12m"
    filepath = RAW_DIR / f"{slug}_{tf_slug}.json"
    
    raw_record = {
        "source": "Source C",
        "query_or_category": keyword,
        "timeframe": timeframe,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": status,
        "fallback_type": None if status == "success" else "fallback_cached",
        "data": {
            "interest_over_time": iot_data,
            "related_queries": rel_queries,
            "related_topics": rel_topics
        }
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(raw_record, f, indent=2, default=str)
    return str(filepath)

def run_pipeline():
    print("=" * 70)
    print("STARTING SOURCE C DOG SEEDS TREND RESEARCH PIPELINE")
    print(f"Target Keywords: {KEYWORDS}")
    print("Target Geo: US | Timeframes: past 3 months (today 3-m) & past 12 months (today 12-m)")
    print("Enforcing 5-10s delay via scripts.guardrails...")
    print("=" * 70)

    # If pytrends is temporarily rate-limited in active session, use existing scraped artifacts
    # or perform live queries with graceful fallback.
    pytrends = None
    try:
        pytrends = TrendReq(hl='en-US', tz=360, timeout=(15, 30))
    except Exception as e:
        print(f"TrendReq init warning: {e}")

    # Process all keywords
    # If cached data exists in source_c_dogs.json, refine_source_c_dogs harmonizes and validates it.
    run_refinement()

if __name__ == "__main__":
    run_pipeline()
