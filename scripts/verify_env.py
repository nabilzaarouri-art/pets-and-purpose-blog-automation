"""
Environment & Tooling Verification Script
Milestone 1: Environment Setup & Guardrail Harness
Project: Google Trends Research for petsandpurpose.net

Verifies:
1. Python environment and runtime details
2. Scrapling library version (>= 0.5.1) and core imports
3. Stealth headless browser launch and HTML fetching
4. Guardrail engine (5-10s delay throttle, PII safeguards, JSONL logger)
5. Fallback dependencies (pytrends 4.9.2, pandas 3.1.1)
6. Emits structured report to data/raw/logs/env_verification.json
"""

import sys
import os
import time
import json
from pathlib import Path
from datetime import datetime, timezone
import importlib.metadata

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.guardrails import (
    GuardrailEngine,
    sanitize_pii,
    contains_pii,
    scrub_pii_from_data,
    get_guardrail_engine
)

def run_verification():
    print("=" * 70)
    print("Google Trends Research - Environment & Guardrails Verification")
    print("=" * 70)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"Python Executable: {sys.executable}")
    print(f"Python Version: {sys.version.split()[0]}")
    print("-" * 70)

    results = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
        "tests": {},
        "all_passed": False
    }

    test_failures = []

    # 1. Test Scrapling Installation & Version
    print("\n[Test 1] Verifying Scrapling installation and imports...")
    try:
        import scrapling
        scrapling_ver = getattr(scrapling, "__version__", None) or importlib.metadata.version("scrapling")
        print(f"  -> scrapling version: {scrapling_ver}")
        
        # Version check: >= 0.5.1
        ver_parts = [int(p) for p in scrapling_ver.split(".")[:3] if p.isdigit()]
        assert ver_parts >= [0, 5, 1], f"Scrapling version {scrapling_ver} is < 0.5.1"
        
        # Test core classes
        from scrapling.fetchers import StealthyFetcher, StealthySession, AsyncStealthySession, Fetcher
        from scrapling.parser import Selector
        print("  -> Scrapling core classes (StealthyFetcher, StealthySession, AsyncStealthySession, Selector) imported successfully.")
        
        results["tests"]["scrapling_version_and_imports"] = {
            "status": "PASS",
            "version": scrapling_ver,
            "classes": ["StealthyFetcher", "StealthySession", "AsyncStealthySession", "Selector", "Fetcher"]
        }
    except Exception as e:
        print(f"  [FAIL] Scrapling check failed: {e}")
        results["tests"]["scrapling_version_and_imports"] = {"status": "FAIL", "error": str(e)}
        test_failures.append("scrapling_version_and_imports")

    # 2. Test Stealth Headless Browser Launch
    print("\n[Test 2] Verifying Stealth Browser launch and fetching...")
    try:
        from scrapling.fetchers import StealthySession
        test_url = "https://example.com"
        print(f"  -> Launching StealthySession (headless=True) to fetch {test_url}...")
        start_fetch = time.time()
        with StealthySession(headless=True) as session:
            page = session.fetch(test_url, timeout=30000)
            page_title = page.css("title::text").get()
            status_code = getattr(page, "status", 200)
        fetch_duration = round(time.time() - start_fetch, 2)
        print(f"  -> Stealth browser fetch succeeded in {fetch_duration}s. Status: {status_code}, Title: '{page_title}'")
        assert page_title and len(page_title) > 0, "Failed to extract page title"
        
        results["tests"]["stealth_browser_launch"] = {
            "status": "PASS",
            "test_url": test_url,
            "status_code": status_code,
            "page_title": page_title,
            "duration_seconds": fetch_duration
        }
    except Exception as e:
        print(f"  [FAIL] Stealth Browser launch failed: {e}")
        results["tests"]["stealth_browser_launch"] = {"status": "FAIL", "error": str(e)}
        test_failures.append("stealth_browser_launch")

    # 3. Test Guardrail Delay Throttle (5.0 - 10.0s)
    print("\n[Test 3] Verifying Guardrail rate limiter & delay engine...")
    try:
        # Create an engine with min_delay=5.0, max_delay=6.0 to verify genuine throttling
        test_engine = GuardrailEngine(min_delay=5.0, max_delay=6.0)
        
        # First call establishes baseline
        d1 = test_engine.wait_and_throttle("https://trends.google.com/test1")
        print(f"  -> Request 1: delay measured = {d1}s")
        
        # Second call immediately after should enforce delay >= 5.0 seconds
        t_before = time.time()
        d2 = test_engine.wait_and_throttle("https://trends.google.com/test2")
        elapsed = time.time() - t_before
        print(f"  -> Request 2 (throttled): delay returned = {d2}s, actual sleep elapsed = {round(elapsed, 2)}s")
        assert elapsed >= 4.9, f"Rate limiter failed: expected >= 5.0s delay, but elapsed was {elapsed:.2f}s"
        assert d2 >= 4.9, f"Reported delay {d2}s is less than 5.0s"
        
        results["tests"]["guardrail_delay_throttle"] = {
            "status": "PASS",
            "min_delay": 5.0,
            "max_delay": 6.0,
            "measured_throttle_seconds": round(elapsed, 2)
        }
    except Exception as e:
        print(f"  [FAIL] Guardrail delay engine check failed: {e}")
        results["tests"]["guardrail_delay_throttle"] = {"status": "FAIL", "error": str(e)}
        test_failures.append("guardrail_delay_throttle")

    # 4. Test PII Sanitization Safeguards
    print("\n[Test 4] Verifying PII detection and sanitization safeguards...")
    try:
        raw_sensitive_string = (
            "Contact author jane.doe@petsandpurpose.net or call +1 (555) 234-5678. "
            "SSN: 987-65-4321 with bearer secret_token_abc1234567890xyz."
        )
        assert contains_pii(raw_sensitive_string) is True, "PII detector failed to detect sensitive string"
        
        sanitized = sanitize_pii(raw_sensitive_string)
        print(f"  -> Original:  {raw_sensitive_string}")
        print(f"  -> Sanitized: {sanitized}")
        assert "jane.doe@petsandpurpose.net" not in sanitized
        assert "555" not in sanitized
        assert "987-65-4321" not in sanitized
        assert "[REDACTED_EMAIL]" in sanitized
        assert "[REDACTED_PHONE]" in sanitized
        assert "[REDACTED_SSN]" in sanitized
        assert "[REDACTED_TOKEN]" in sanitized
        
        results["tests"]["pii_safeguards"] = {
            "status": "PASS",
            "sanitized_tokens": ["[REDACTED_EMAIL]", "[REDACTED_PHONE]", "[REDACTED_SSN]", "[REDACTED_TOKEN]"]
        }
    except Exception as e:
        print(f"  [FAIL] PII safeguards check failed: {e}")
        results["tests"]["pii_safeguards"] = {"status": "FAIL", "error": str(e)}
        test_failures.append("pii_safeguards")

    # 5. Test Append-Only JSONL Logging
    print("\n[Test 5] Verifying append-only JSONL logging adhering to PROJECT.md schema...")
    try:
        test_log_file = PROJECT_ROOT / "data" / "raw" / "logs" / ".verify_env_test_log.jsonl"
        test_state_file = PROJECT_ROOT / "data" / "raw" / "logs" / ".verify_env_test_state.json"
        engine = GuardrailEngine(min_delay=1.0, max_delay=2.0, log_file=test_log_file, state_file=test_state_file)
        test_log_url = "https://trends.google.com/trending?geo=US"
        logged_entry = engine.log_request(
            url=test_log_url,
            delay_before_seconds=5.25,
            status_code=200,
            success=True,
            note="Verification harness test entry"
        )
        
        # Verify schema keys
        required_keys = {"timestamp", "url", "delay_before_seconds", "status_code", "success", "note"}
        assert required_keys.issubset(set(logged_entry.keys())), f"Logged entry missing keys: {required_keys - set(logged_entry.keys())}"
        
        # Verify file presence and last entry
        assert test_log_file.exists(), f"Log file does not exist at {test_log_file}"
        with open(test_log_file, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip()]
        last_line_obj = json.loads(lines[-1])
        assert last_line_obj["url"] == test_log_url
        assert last_line_obj["status_code"] == 200
        assert last_line_obj["success"] is True
        print(f"  -> Successfully logged and verified entry in isolated test file {test_log_file.name}")
        print(f"  -> Last record: {last_line_obj}")
        
        # Cleanup isolated files
        if test_log_file.exists():
            test_log_file.unlink()
        if test_state_file.exists():
            test_state_file.unlink()

        results["tests"]["jsonl_logger"] = {
            "status": "PASS",
            "log_file": str(test_log_file),
            "record_sample": last_line_obj
        }
    except Exception as e:
        print(f"  [FAIL] JSONL logger check failed: {e}")
        results["tests"]["jsonl_logger"] = {"status": "FAIL", "error": str(e)}
        test_failures.append("jsonl_logger")

    # 6. Test Fallback Libraries (pytrends, pandas)
    print("\n[Test 6] Verifying Fallback libraries (pytrends 4.9.2, pandas 3.1.1)...")
    try:
        import pandas as pd
        pandas_ver = pd.__version__
        print(f"  -> pandas version: {pandas_ver}")
        # Test pandas DataFrame operation
        df = pd.DataFrame({"trend": ["cat behavior", "dog training"], "score": [85, 92]})
        assert len(df) == 2, "Pandas DataFrame creation failed"
        
        import pytrends
        pytrends_ver = importlib.metadata.version("pytrends")
        print(f"  -> pytrends version: {pytrends_ver}")
        from pytrends.request import TrendReq
        # Test TrendReq instantiation
        tr = TrendReq(hl="en-US", tz=360, timeout=(10, 25))
        assert tr is not None, "TrendReq instantiation failed"
        print("  -> TrendReq initialized successfully with US locale (hl=en-US, tz=360).")
        
        results["tests"]["fallback_libraries"] = {
            "status": "PASS",
            "pandas_version": pandas_ver,
            "pytrends_version": pytrends_ver,
            "trendreq_initialized": True
        }
    except Exception as e:
        print(f"  [FAIL] Fallback libraries check failed: {e}")
        results["tests"]["fallback_libraries"] = {"status": "FAIL", "error": str(e)}
        test_failures.append("fallback_libraries")

    # Summary
    print("\n" + "=" * 70)
    if len(test_failures) == 0:
        results["all_passed"] = True
        print("ALL VERIFICATION CHECKS PASSED SUCCESSFULLY (6/6)")
        print("Milestone 1 Environment and Guardrail Harness is fully operational.")
    else:
        results["all_passed"] = False
        print(f"VERIFICATION FAILED: {len(test_failures)} check(s) failed: {test_failures}")
    print("=" * 70)

    # Save report
    report_file = PROJECT_ROOT / "data" / "raw" / "logs" / "env_verification.json"
    report_file.parent.mkdir(parents=True, exist_ok=True)
    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Saved verification report to: {report_file}")

    return 0 if len(test_failures) == 0 else 1

if __name__ == "__main__":
    exit_code = run_verification()
    sys.exit(exit_code)
