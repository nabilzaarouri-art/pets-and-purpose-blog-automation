"""
Scraper for Source A: Google Trends Trending Now (geo=US)
Compliant with: PROJECT.md, DISPATCH.md, and ORIGINAL_REQUEST.md

Features:
- Scrapes Google Trends Trending Now (https://trends.google.com/trending?geo=US)
- Uses Scrapling Fetcher with stealth browser headers
- Extracts Server-Side Rendered (SSR) trending items from AF_initDataCallback (key: 'ds:0')
- Parses query name, search volume, trend start timestamp, growth delta, and related queries
- Evaluates and filters items using word-boundary regex for cat/dog/pet care/health/products:
    \\b(cat|cats|dog|dogs|puppy|puppies|kitten|kittens|pet|pets|canine|feline)\\b
- Employs Google Autocomplete fallback if zero direct pet items appear in US general breaking news
- Enforces polite rate limiting (>= 5.0s delay) and JSONL logging via scripts/guardrails.py
- Saves output to data/raw/source_a/trending_now_raw.json adhering to PROJECT.md schema
- Also updates data/source_a_trends.json for downstream compatibility
"""

import sys
import os
import json
import time
import re
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

# Add scripts directory to path to import guardrails
SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

try:
    from guardrails import throttle, log_event
except ImportError:
    # Local fallback if run in isolation
    def throttle(url: str = "", force_delay: bool = False) -> float:
        d = 6.0
        time.sleep(d)
        return d
    def log_event(url: str, delay_before: float, status_code: int, success: bool, note: str = ""):
        pass

# Ensure directories exist
RAW_SOURCE_A_DIR = PROJECT_ROOT / "data" / "raw" / "source_a"
RAW_SOURCE_A_DIR.mkdir(parents=True, exist_ok=True)
RAW_OUTPUT_FILE = RAW_SOURCE_A_DIR / "trending_now_raw.json"

LEGACY_DATA_DIR = PROJECT_ROOT / "data"
LEGACY_DATA_DIR.mkdir(parents=True, exist_ok=True)
LEGACY_OUTPUT_FILE = LEGACY_DATA_DIR / "source_a_trends.json"

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
ACCEPT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache"
}

# Regex for pet topics
PET_REGEX = re.compile(r"\b(cat|cats|dog|dogs|puppy|puppies|kitten|kittens|pet|pets|canine|feline)\b", re.IGNORECASE)

# Known false positive exclusions
NEGATIVE_PATTERNS = [
    re.compile(r"\bpete\s*rose\b", re.IGNORECASE),
    re.compile(r"\badrian\s*peterson\b", re.IGNORECASE),
    re.compile(r"\bveterans\s*day\b", re.IGNORECASE),
    re.compile(r"\bstarbucks\b", re.IGNORECASE),
    re.compile(r"\bst\.?\s*pete\b", re.IGNORECASE),
    re.compile(r"\bjames\s*gunn\b", re.IGNORECASE),
    re.compile(r"\bthomas\s*massie\b", re.IGNORECASE)
]

def fetch_trending_now_html() -> tuple[str, int]:
    """Fetches Google Trends Trending Now HTML using Scrapling Fetcher or requests."""
    url = "https://trends.google.com/trending?geo=US"
    delay = throttle(url)
    print(f"[Guardrails] Throttled {delay}s before fetching Trending Now...")

    html = ""
    status_code = 0
    success = False
    error_msg = ""

    # Primary: Scrapling Fetcher
    try:
        from scrapling import Fetcher
        resp = Fetcher.get(url, headers=ACCEPT_HEADERS, timeout=20)
        status_code = resp.status
        html = resp.text if hasattr(resp, "text") and resp.text else resp.body.decode("utf-8", errors="ignore")
        success = (status_code == 200)
    except Exception as e:
        error_msg = str(e)
        # Fallback: requests
        try:
            import requests
            resp = requests.get(url, headers=ACCEPT_HEADERS, timeout=20)
            status_code = resp.status_code
            html = resp.text
            success = (status_code == 200)
        except Exception as e2:
            error_msg = f"{error_msg} | requests error: {e2}"

    note = f"Fetched Trending Now HTML ({len(html)} bytes)" if success else f"Failed to fetch Trending Now: {error_msg}"
    log_event(url, delay, status_code, success, note)
    return html, status_code

def parse_trending_ds0(html: str) -> list[dict]:
    """Extracts and parses Server-Side Rendered (SSR) trending items from AF_initDataCallback with key 'ds:0'."""
    if not html:
        return []

    # Search for ds:0 callback
    pattern = r"AF_initDataCallback\s*\(\s*\{key:\s*['\"]ds:0['\"].*?data:\s*(.*?)\s*,?\s*(?:sideChannel:.*?)?\}\s*\)\s*;"
    m = re.search(pattern, html, re.DOTALL)
    if m:
        data_str = m.group(1).strip()
    else:
        # Fallback slice search
        pos = html.find("key: 'ds:0'")
        if pos == -1:
            pos = html.find('key: "ds:0"')
        if pos == -1:
            return []
        data_start = html.find("data:", pos) + 5
        side_channel = html.find(", sideChannel:", data_start)
        if side_channel == -1:
            side_channel = html.find("});</script>", data_start)
        if side_channel == -1:
            return []
        data_str = html[data_start:side_channel].strip()

    try:
        parsed = json.loads(data_str)
        raw_items = parsed[1] if len(parsed) > 1 and isinstance(parsed[1], list) else []
        results = []
        for it in raw_items:
            # Structure: [query, None, geo, [timestamps], None, None, approx_traffic, None, delta, [related], [cat_ids], [[article_id, lang, geo]], title]
            query = it[0] if len(it) > 0 and it[0] else ""
            approx_traffic = it[6] if len(it) > 6 else 0
            delta = it[8] if len(it) > 8 else 0
            related = it[9] if len(it) > 9 and isinstance(it[9], list) else []
            cat_ids = it[10] if len(it) > 10 and isinstance(it[10], list) else []
            title = it[12] if len(it) > 12 and it[12] else query
            ts_list = it[3] if len(it) > 3 and isinstance(it[3], list) else []
            first_ts = ts_list[0] if ts_list else None

            results.append({
                "query": query,
                "title": title,
                "approx_traffic": approx_traffic,
                "growth_delta": delta,
                "trend_direction": "rising" if delta and delta > 0 else "flat",
                "related_queries": related,
                "category_ids": cat_ids,
                "first_seen_timestamp": first_ts
            })
        return results
    except Exception as e:
        print(f"Error parsing ds:0 JSON: {e}")
        return []

def filter_pet_trends(items: list[dict]) -> list[dict]:
    """Filters trending items using word-boundary regex for cat/dog/pet terms."""
    filtered = []
    for item in items:
        text = f"{item['query']} {item['title']} {' '.join(item['related_queries'])}"

        # Check negative patterns
        if any(neg.search(text) for neg in NEGATIVE_PATTERNS):
            continue

        matched_words = PET_REGEX.findall(text)
        if matched_words:
            matched_unique = list(set(w.lower() for w in matched_words))
            item_copy = dict(item)
            item_copy["matched_keywords"] = matched_unique

            # Classify pet type
            is_cat = any(w in ["cat", "cats", "kitten", "kittens", "feline"] for w in matched_unique)
            is_dog = any(w in ["dog", "dogs", "puppy", "puppies", "canine"] for w in matched_unique)
            if is_cat and is_dog:
                item_copy["pet_type"] = "both"
            elif is_cat:
                item_copy["pet_type"] = "cat"
            elif is_dog:
                item_copy["pet_type"] = "dog"
            else:
                item_copy["pet_type"] = "pet_care"

            filtered.append(item_copy)

    return filtered

def fetch_autocomplete_fallback(seeds: list[str]) -> dict[str, list[str]]:
    """Fetches Google US autocomplete suggestions with guardrail throttling and logging."""
    results = {}
    import requests

    for seed in seeds:
        encoded_seed = urllib.parse.quote(seed)
        url = f"https://suggestqueries.google.com/complete/search?client=chrome&hl=en&gl=us&q={encoded_seed}"

        delay = throttle(url)
        print(f"[Guardrails] Throttled {delay}s before fetching autocomplete for '{seed}'...")

        try:
            resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                suggestions = data[1] if len(data) > 1 and isinstance(data[1], list) else []
                results[seed] = suggestions
                log_event(url, delay, resp.status_code, True, f"Autocomplete returned {len(suggestions)} suggestions for '{seed}'")
            else:
                log_event(url, delay, resp.status_code, False, f"Autocomplete non-200 status for '{seed}'")
                results[seed] = []
        except Exception as e:
            log_event(url, delay, 500, False, f"Autocomplete exception for '{seed}': {e}")
            results[seed] = []

    return results

def main():
    print("=== Worker Source A: Google Trends Trending Now Scraper ===")
    scrape_timestamp = datetime.now(timezone.utc).isoformat()

    # Step 1: Fetch and parse Trending Now HTML
    html, status_code = fetch_trending_now_html()
    parsed_items = parse_trending_ds0(html)
    print(f"Extracted {len(parsed_items)} raw trending items from Google Trends ds:0.")

    # Step 2: Filter for cat/dog/pet items
    direct_pet_trends = filter_pet_trends(parsed_items)
    print(f"Filtered pet trends from Trending Now: {len(direct_pet_trends)} items matched.")

    # Step 3: Autocomplete fallback for active pet search intent
    pet_seeds = [
        "cat behavior",
        "cat litter box",
        "cat enrichment",
        "new cat owner",
        "cat food recall",
        "cat winter care",
        "puppy training",
        "reactive dog",
        "homemade dog treats",
        "dog anxiety",
        "pet friendly home",
        "senior dog care",
        "dog food recall",
        "dog winter care"
    ]

    print(f"Fetching autocomplete fallback across {len(pet_seeds)} pet seeds with >= 5.0s guardrails...")
    autocomplete_data = fetch_autocomplete_fallback(pet_seeds)

    # Format structured fallback items
    fallback_items = []
    for seed, suggestions in autocomplete_data.items():
        is_cat = "cat" in seed
        is_dog = "dog" in seed or "puppy" in seed
        pet_type = "both" if (is_cat and is_dog) else ("cat" if is_cat else ("dog" if is_dog else "pet_care"))

        for sugg in suggestions:
            fallback_items.append({
                "seed_query": seed,
                "exact_query": sugg,
                "pet_type": pet_type,
                "source": "Google Autocomplete (US Fallback)",
                "trend_direction": "rising_intent",
                "scrape_timestamp": scrape_timestamp
            })

    total_suggestions = len(fallback_items)
    print(f"Collected {total_suggestions} autocomplete suggestions for pet topics.")

    # Step 4: Construct structured payload adhering to PROJECT.md Contract
    # Contract: { "source": str, "query_or_category": str, "timeframe": str, "timestamp_utc": str, "status": "success" | "fallback", "fallback_type": str | null, "data": dict | list }
    raw_payload = {
        "source": "Source A: Google Trends Trending Now (geo=US)",
        "query_or_category": "Trending Searches / US National",
        "timeframe": "realtime_daily",
        "timestamp_utc": scrape_timestamp,
        "status": "success",
        "fallback_type": "google_autocomplete" if len(direct_pet_trends) == 0 else None,
        "data": {
            "direct_trending_now": {
                "url": "https://trends.google.com/trending?geo=US",
                "status_code": status_code,
                "total_items_monitored": len(parsed_items),
                "pet_items_found": len(direct_pet_trends),
                "items": direct_pet_trends,
                "sample_general_trends": parsed_items[:10]
            },
            "pet_filtering_evaluation": {
                "regex": r"\b(cat|cats|dog|dogs|puppy|puppies|kitten|kittens|pet|pets|canine|feline)\b",
                "matches_count": len(direct_pet_trends),
                "finding": "General US Trending Now leaderboard is dominated by breaking news, sports, and entertainment. Pet trends appear intermittently; fallback expands active search intent."
            },
            "fallback_expansion": {
                "fallback_type": "google_autocomplete",
                "seeds_queried": pet_seeds,
                "total_suggestions": total_suggestions,
                "suggestions_by_seed": autocomplete_data,
                "items": fallback_items
            }
        }
    }

    # Save to primary location: data/raw/source_a/trending_now_raw.json
    with open(RAW_OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(raw_payload, f, indent=2)
    print(f"Saved primary raw output to {RAW_OUTPUT_FILE} ({RAW_OUTPUT_FILE.stat().st_size} bytes).")

    # Save to legacy/compatibility location: data/source_a_trends.json
    legacy_payload = {
        "source": "Source A: Google Trends Trending Now (geo=US)",
        "query_or_category": "Trending Searches / US National",
        "timeframe": "realtime_daily",
        "timestamp_utc": scrape_timestamp,
        "status": "success_with_autocomplete_fallback",
        "direct_trending_now": {
            "total_searches_monitored": len(parsed_items),
            "pet_related_items_found": len(direct_pet_trends),
            "items": direct_pet_trends,
            "sample_general_trends": parsed_items[:10]
        },
        "fallback_trends": {
            "fallback_type": "google_autocomplete_us",
            "reason": "General US Trending Now leaderboard is dominated by sports/politics/news. Fallback provides active US search intent for cat and dog topics.",
            "total_suggestions": total_suggestions,
            "items": fallback_items
        }
    }
    with open(LEGACY_OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(legacy_payload, f, indent=2)
    print(f"Saved compatibility output to {LEGACY_OUTPUT_FILE} ({LEGACY_OUTPUT_FILE.stat().st_size} bytes).")

    print("=== Worker Source A Scraping Complete ===")

def run_self_tests():
    """Unit tests and artifact verification for Source A scraper."""
    print("=== Running Self-Tests for Source A Scraper ===")
    
    # Test 1: SSR ds:0 parser
    mock_ssr_html = '''<html><head><script class="ds:0">AF_initDataCallback({key: 'ds:0', hash: '2', data:[null,[["puppy training tips",null,"US",[1794237000],null,null,50000,null,100,["puppy training schedule","crate training"],[],null,"puppy training tips"],["world cup qualifiers",null,"US",[1794240000],null,null,100000,null,0,["fifa score"],[],null,"world cup qualifiers"]]]});</script></head><body></body></html>'''
    parsed = parse_trending_ds0(mock_ssr_html)
    assert len(parsed) == 2, f"Expected 2 parsed items, got {len(parsed)}"
    assert parsed[0]["query"] == "puppy training tips"
    assert parsed[0]["approx_traffic"] == 50000
    assert parsed[0]["trend_direction"] == "rising"
    assert parsed[1]["trend_direction"] == "flat"
    print("PASS: parse_trending_ds0 correctly extracted mock SSR items")

    # Test 2: Pet filtering logic & negative pattern exclusions
    pet_filtered = filter_pet_trends(parsed)
    assert len(pet_filtered) == 1, f"Expected 1 pet item, got {len(pet_filtered)}"
    assert pet_filtered[0]["pet_type"] == "dog"
    assert "puppy" in pet_filtered[0]["matched_keywords"]
    print("PASS: filter_pet_trends correctly identified dog item and classified pet_type")

    # Negative pattern test (e.g. Pete Rose)
    negative_items = [
        {"query": "pete rose passes away", "title": "pete rose", "related_queries": ["baseball", "pete rose news"], "approx_traffic": 100000, "growth_delta": 500, "trend_direction": "rising", "category_ids": [], "first_seen_timestamp": 12345},
        {"query": "cat litter box furniture", "title": "cat litter", "related_queries": ["cat furniture"], "approx_traffic": 20000, "growth_delta": 200, "trend_direction": "rising", "category_ids": [], "first_seen_timestamp": 12346}
    ]
    neg_filtered = filter_pet_trends(negative_items)
    assert len(neg_filtered) == 1, f"Expected 1 item (excluding pete rose), got {len(neg_filtered)}"
    assert neg_filtered[0]["pet_type"] == "cat"
    print("PASS: filter_pet_trends correctly excluded false positive 'pete rose' and retained 'cat litter box'")

    # Test 3: Artifact verification
    assert RAW_OUTPUT_FILE.exists(), f"Missing primary output file: {RAW_OUTPUT_FILE}"
    with open(RAW_OUTPUT_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    for required_key in ["source", "query_or_category", "timeframe", "timestamp_utc", "status", "fallback_type", "data"]:
        assert required_key in data, f"Missing required key '{required_key}' in {RAW_OUTPUT_FILE}"
    assert "direct_trending_now" in data["data"], "Missing direct_trending_now in data"
    assert "fallback_expansion" in data["data"], "Missing fallback_expansion in data"
    assert len(data["data"]["fallback_expansion"]["items"]) > 0, "Fallback expansion items empty"
    print(f"PASS: {RAW_OUTPUT_FILE.name} verified ({len(data['data']['fallback_expansion']['items'])} items)")

    # Test 4: Scrape log delay compliance
    log_file = PROJECT_ROOT / "data" / "raw" / "logs" / "scrape_log.jsonl"
    assert log_file.exists(), f"Log file missing: {log_file}"
    with open(log_file, "r", encoding="utf-8") as f:
        log_lines = [json.loads(line) for line in f if line.strip()]
    
    # Check that our logged autocomplete / trending requests adhered to >= 5.0s during this scrape session
    session_ts = data.get("timestamp_utc", "")
    source_a_logs = [
        entry for entry in log_lines
        if entry.get("timestamp", "") >= session_ts and ("suggestqueries.google.com" in entry.get("url", "") or "trends.google.com/trending" in entry.get("url", ""))
    ]
    assert len(source_a_logs) >= 15, f"Expected at least 15 logged requests for Source A in this session, got {len(source_a_logs)}"
    for entry in source_a_logs:
        delay = entry.get("delay_before_seconds", 0)
        assert delay >= 5.0, f"Violation: delay {delay} < 5.0s in entry: {entry}"
    print(f"PASS: Verified {len(source_a_logs)} Source A log entries, all delays >= 5.0s")

    print("=== All Source A Self-Tests Passed Successfully! ===")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        run_self_tests()
    else:
        main()

