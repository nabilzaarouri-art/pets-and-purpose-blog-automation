"""
Guardrail Harness for Google Trends Scraping
Target: Google Trends / pet research
Compliant with: PROJECT.md & ORIGINAL_REQUEST.md

Features:
- Enforces 5.0 to 10.0 seconds delay between consecutive requests to Google / target domains
- Cross-process and in-process rate limiting via timestamp tracking
- Append-only JSONL logging adhering to PROJECT.md schema:
    { "timestamp": str, "url": str, "delay_before_seconds": float, "status_code": int, "success": bool, "note": str }
- Data privacy & PII safeguards: sanitizes email addresses, phone numbers, SSNs, API tokens
"""

import os
import sys
import time
import json
import random
import re
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Union

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOG_DIR = PROJECT_ROOT / "data" / "raw" / "logs"
DEFAULT_LOG_FILE = DEFAULT_LOG_DIR / "scrape_log.jsonl"
STATE_FILE = DEFAULT_LOG_DIR / ".throttle_state.json"

# Regex patterns for detecting and sanitizing PII
AUTH_TOKEN_REGEX = re.compile(r"(?:bearer\s+[a-zA-Z0-9_\-\.]{12,}|(?:api[_-]?key|secret[_-]?token|secret|token)[\s:=_-]+['\"]?[a-zA-Z0-9_\-\.]{12,}['\"]?)", re.IGNORECASE)
EMAIL_REGEX = re.compile(r"\b[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+\b")
SSN_REGEX = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
PHONE_REGEX = re.compile(r"(?<![a-zA-Z0-9_])(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}(?![a-zA-Z0-9_])")

def sanitize_pii(text: str) -> str:
    """Sanitizes sensitive personal identifying information from strings."""
    if not isinstance(text, str):
        return text
    text = AUTH_TOKEN_REGEX.sub("[REDACTED_TOKEN]", text)
    text = EMAIL_REGEX.sub("[REDACTED_EMAIL]", text)
    text = SSN_REGEX.sub("[REDACTED_SSN]", text)
    text = PHONE_REGEX.sub("[REDACTED_PHONE]", text)
    return text

def contains_pii(text: str) -> bool:
    """Returns True if any PII pattern is matched."""
    if not isinstance(text, str):
        return False
    return bool(
        AUTH_TOKEN_REGEX.search(text)
        or EMAIL_REGEX.search(text)
        or SSN_REGEX.search(text)
        or PHONE_REGEX.search(text)
    )

def scrub_pii_from_data(data: Any) -> Any:
    """Recursively traverses dictionaries, lists, and strings to sanitize PII."""
    if isinstance(data, str):
        return sanitize_pii(data)
    elif isinstance(data, dict):
        return {k: scrub_pii_from_data(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [scrub_pii_from_data(item) for item in data]
    return data

class GuardrailEngine:
    def __init__(
        self,
        min_delay: float = 5.0,
        max_delay: float = 10.0,
        log_file: Union[str, Path] = DEFAULT_LOG_FILE,
        state_file: Union[str, Path] = STATE_FILE,
        enforce_cross_process: bool = True
    ):
        self.min_delay = float(min_delay)
        self.max_delay = float(max_delay)
        self.log_file = Path(log_file)
        self.state_file = Path(state_file)
        self.enforce_cross_process = enforce_cross_process
        self.last_request_time = 0.0

        # Ensure log directory exists
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def _get_last_timestamp(self) -> float:
        """Get the latest request timestamp across memory and state file."""
        latest = self.last_request_time
        if self.enforce_cross_process and self.state_file.exists():
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    file_ts = float(data.get("last_request_time", 0.0))
                    if file_ts > latest:
                        latest = file_ts
            except Exception:
                pass
        return latest

    def _update_last_timestamp(self, ts: float, url: str):
        """Update last request timestamp in memory and state file."""
        self.last_request_time = ts
        if self.enforce_cross_process:
            try:
                with open(self.state_file, "w", encoding="utf-8") as f:
                    json.dump({"last_request_time": ts, "url": sanitize_pii(url)}, f)
            except Exception:
                pass

    def wait_and_throttle(
        self,
        url: str = "",
        min_delay: Optional[float] = None,
        max_delay: Optional[float] = None,
        force_delay: bool = False
    ) -> float:
        """
        Enforces a polite jitter delay between min_delay and max_delay (default 5.0 - 10.0s).
        If consecutive requests occur within this window, sleeps for the remaining time.
        Returns the actual delay elapsed in seconds (rounded to 2 decimal places).
        """
        min_d = float(min_delay) if min_delay is not None else self.min_delay
        max_d = float(max_delay) if max_delay is not None else self.max_delay
        target_delay = random.uniform(min_d, max_d)
        
        last_ts = self._get_last_timestamp()
        now = time.time()
        
        if last_ts > 0:
            elapsed = now - last_ts
            if elapsed < target_delay:
                sleep_duration = target_delay - elapsed
                time.sleep(sleep_duration)
                actual_delay = elapsed + sleep_duration
            else:
                actual_delay = elapsed
        elif force_delay:
            time.sleep(target_delay)
            actual_delay = target_delay
        else:
            actual_delay = 0.0
            
        finish_now = time.time()
        self._update_last_timestamp(finish_now, url)
        return round(actual_delay, 2)

    def log_request(
        self,
        url: str,
        delay_before_seconds: float,
        status_code: int,
        success: bool,
        note: str = ""
    ) -> Dict[str, Any]:
        """
        Appends an entry to the JSONL log file adhering to the PROJECT.md schema:
        { "timestamp": str, "url": str, "delay_before_seconds": float, "status_code": int, "success": bool, "note": str }
        """
        clean_url = sanitize_pii(str(url))
        clean_note = sanitize_pii(str(note))
        
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "url": clean_url,
            "delay_before_seconds": round(float(delay_before_seconds), 2),
            "status_code": int(status_code),
            "success": bool(success),
            "note": clean_note
        }
        
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
            f.flush()
            
        return entry

# Global singleton instance for easy import
_default_engine: Optional[GuardrailEngine] = None

def get_guardrail_engine() -> GuardrailEngine:
    global _default_engine
    if _default_engine is None:
        _default_engine = GuardrailEngine()
    return _default_engine

def throttle(url: str = "", force_delay: bool = False) -> float:
    return get_guardrail_engine().wait_and_throttle(url, force_delay=force_delay)

def log_event(url: str, delay_before: float, status_code: int, success: bool, note: str = "") -> Dict[str, Any]:
    return get_guardrail_engine().log_request(url, delay_before, status_code, success, note)

if __name__ == "__main__":
    print("Testing Guardrail Engine...")
    test_log_file = DEFAULT_LOG_DIR / ".test_guardrails.jsonl"
    test_state_file = DEFAULT_LOG_DIR / ".test_throttle_state.json"
    engine = GuardrailEngine(min_delay=1.0, max_delay=2.0, log_file=test_log_file, state_file=test_state_file)
    
    # Test PII sanitization
    test_str = "Contact admin@example.com or call 555-123-4567, SSN: 123-45-6789"
    sanitized = sanitize_pii(test_str)
    print("Sanitized text:", sanitized)
    assert "[REDACTED_EMAIL]" in sanitized
    assert "[REDACTED_PHONE]" in sanitized
    assert "[REDACTED_SSN]" in sanitized
    
    # Test throttle
    d1 = engine.wait_and_throttle("https://test.google.com/1")
    print(f"Call 1 delay: {d1}s")
    d2 = engine.wait_and_throttle("https://test.google.com/2")
    print(f"Call 2 delay: {d2}s (throttled)")
    assert d2 >= 1.0, f"Expected d2 >= 1.0, got {d2}"
    
    # Test logging
    logged = engine.log_request("https://test.google.com/2", d2, 200, True, "Self test entry")
    print("Logged entry:", logged)
    assert logged["success"] is True
    assert logged["status_code"] == 200
    
    # Clean up isolated test files
    if test_log_file.exists():
        test_log_file.unlink()
    if test_state_file.exists():
        test_state_file.unlink()
    print("Guardrail Engine self-test passed!")
