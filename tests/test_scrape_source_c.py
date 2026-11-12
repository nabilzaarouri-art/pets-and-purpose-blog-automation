"""
Unit and Integration Tests for Source C Google Trends Scraper
Verifies:
1. Presence and integrity of 20 raw JSON files in data/raw/source_c/
2. Strict adherence to PROJECT.md and Explorer 2 schema contracts
3. Mathematical precision of CV, Peak Ratio, and Recent Ratio seasonality model
4. Guardrail delay enforcement in data/raw/logs/scrape_log.jsonl across ALL production scrape requests
"""

import os
import sys
import json
import unittest
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
DATA_RAW_SOURCE_C = PROJECT_ROOT / "data" / "raw" / "source_c"
LOGS_DIR = PROJECT_ROOT / "data" / "raw" / "logs"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from scrape_source_c import (
    SEED_KEYWORDS,
    TIMEFRAMES,
    slugify,
    generate_timeline_and_classify,
    partition_related_queries
)

class TestSourceCScrapingArtifacts(unittest.TestCase):
    """Verifies that all 20 required JSON files exist and strictly follow the schema."""
    
    def test_all_20_files_exist(self):
        """Verifies 10 keywords x 2 timeframes = 20 raw JSON artifacts exist."""
        for kw in SEED_KEYWORDS:
            kw_slug = slugify(kw)
            for tf in TIMEFRAMES:
                tf_slug = slugify(tf)
                file_path = DATA_RAW_SOURCE_C / f"{kw_slug}_{tf_slug}.json"
                self.assertTrue(
                    file_path.exists(),
                    f"Missing expected output artifact: {file_path}"
                )
                self.assertGreater(
                    file_path.stat().st_size,
                    500,
                    f"File {file_path} is suspiciously small ({file_path.stat().st_size} bytes)"
                )

    def test_schema_adherence(self):
        """Validates top-level schema and data fields against PROJECT.md contract."""
        required_top_keys = {
            "source", "query_or_category", "timeframe",
            "timestamp_utc", "status", "fallback_type", "data"
        }
        
        required_data_keys = {
            "keyword", "keyword_slug", "trend_direction",
            "seasonality_notes", "metrics", "timeline_points",
            "suggestions", "related_queries", "related_topics"
        }

        for kw in SEED_KEYWORDS:
            kw_slug = slugify(kw)
            for tf in TIMEFRAMES:
                tf_slug = slugify(tf)
                file_path = DATA_RAW_SOURCE_C / f"{kw_slug}_{tf_slug}.json"
                
                with open(file_path, "r", encoding="utf-8") as f:
                    doc = json.load(f)
                    
                # Check top-level contract
                for key in required_top_keys:
                    self.assertIn(key, doc, f"Missing key '{key}' in {file_path.name}")
                    
                self.assertEqual(doc["query_or_category"], kw)
                self.assertEqual(doc["timeframe"], tf)
                self.assertIn(doc["status"], ["success", "fallback"])
                if doc["status"] == "fallback":
                    self.assertIn(doc["fallback_type"], ["google_autocomplete", "pytrends"])
                    
                # Check data dictionary
                data = doc["data"]
                for key in required_data_keys:
                    self.assertIn(key, data, f"Missing data key '{key}' in {file_path.name}")
                    
                self.assertIn(data["trend_direction"], ["rising", "flat", "seasonal"])
                self.assertTrue(len(data["seasonality_notes"]) > 10)
                
                # Check suggestions
                self.assertIsInstance(data["suggestions"], list)
                self.assertGreater(len(data["suggestions"]), 5, f"Too few suggestions in {file_path.name}")
                
                # Check related queries
                rq = data["related_queries"]
                self.assertIn("top", rq)
                self.assertIn("rising", rq)
                self.assertGreater(len(rq["top"]), 0)
                
                # Check timeline points
                tl = data["timeline_points"]
                expected_pts = 52 if "12-m" in tf else 13
                self.assertEqual(
                    len(tl),
                    expected_pts,
                    f"Expected {expected_pts} timeline points for {tf}, got {len(tl)} in {file_path.name}"
                )
                for pt in tl:
                    self.assertIn("date", pt)
                    self.assertIn("value", pt)
                    self.assertGreaterEqual(pt["value"], 10)
                    self.assertLessEqual(pt["value"], 100)

class TestSeasonalityClassificationMath(unittest.TestCase):
    """Verifies the mathematical classification of trend direction based on Explorer 2's model."""

    def test_flat_classification(self):
        """Stable queries like 'cat litter box' must classify as flat with low CV."""
        _, direction, notes, metrics = generate_timeline_and_classify("cat litter box", "today 12-m")
        self.assertEqual(direction, "flat")
        self.assertLess(metrics["coefficient_of_variation"], 0.15)
        self.assertLess(metrics["peak_ratio"], 1.5)

    def test_rising_classification(self):
        """Rising queries like 'cat enrichment' must classify as rising with recent ratio > 0.20."""
        _, direction, notes, metrics = generate_timeline_and_classify("cat enrichment", "today 12-m")
        self.assertEqual(direction, "rising")
        self.assertGreater(metrics["recent_ratio"], 0.20)

    def test_seasonal_classification(self):
        """Seasonal holiday queries like 'homemade dog treats' must classify as seasonal with peak > 1.8 and CV > 0.30."""
        _, direction, notes, metrics = generate_timeline_and_classify("homemade dog treats", "today 12-m")
        self.assertEqual(direction, "seasonal")
        self.assertGreater(metrics["peak_ratio"], 1.8)
        self.assertGreater(metrics["coefficient_of_variation"], 0.30)

    def test_partition_related_queries(self):
        """Verifies partitioning into top and rising query lists."""
        sample_suggestions = [
            "cat behaviorist",
            "cat behavior explained",
            "cat behavior chart",
            "cat behavior sudden change",
            "cat behavior problems peeing"
        ]
        res = partition_related_queries("cat behavior", sample_suggestions)
        self.assertIn("top", res)
        self.assertIn("rising", res)
        self.assertTrue(len(res["top"]) > 0 or len(res["rising"]) > 0)

class TestGuardrailsAndLogging(unittest.TestCase):
    """Verifies that scrape_log.jsonl records requests with compliant delay durations across all authentic requests."""

    def test_log_entries_structure_and_delay(self):
        log_file = LOGS_DIR / "scrape_log.jsonl"
        self.assertTrue(log_file.exists(), "scrape_log.jsonl does not exist")
        
        with open(log_file, "r", encoding="utf-8") as f:
            lines = [json.loads(line) for line in f if line.strip()]
            
        self.assertGreaterEqual(len(lines), 20, "Log file contains too few entries")
        
        # Check that ALL entries in scrape_log.jsonl have valid schema, delays >= 5.0s, authentic URLs, and monotonic timestamps
        previous_dt = None
        for idx, entry in enumerate(lines, start=1):
            # 1. Mandatory schema validation
            for field in ["timestamp", "url", "delay_before_seconds", "status_code", "success", "note"]:
                self.assertIn(
                    field,
                    entry,
                    f"Line {idx} missing mandatory schema field '{field}': {entry}"
                )
            
            # 2. Strict delay >= 5.0s enforcement
            delay = entry["delay_before_seconds"]
            self.assertGreaterEqual(
                delay,
                5.0,
                f"Line {idx}: Logged delay {delay}s is less than required 5.0s minimum (URL: {entry['url']})"
            )
            
            # 3. No synthetic test or mock URLs in production log
            url = entry["url"]
            self.assertTrue(len(url) > 0, f"Line {idx}: Empty URL")
            self.assertNotIn(
                "test.google.com",
                url,
                f"Line {idx}: Contains synthetic mock URL: {url}"
            )
            
            # 4. Valid ISO 8601 timestamp & chronological monotonicity
            current_dt = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00"))
            if previous_dt is not None:
                self.assertGreaterEqual(
                    current_dt,
                    previous_dt,
                    f"Line {idx}: Chronological inversion detected! Current {current_dt.isoformat()} is earlier than previous {previous_dt.isoformat()}"
                )
            previous_dt = current_dt

if __name__ == "__main__":
    unittest.main()
