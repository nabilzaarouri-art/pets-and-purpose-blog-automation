"""
scripts/verify_all_deliverables.py
Exhaustive verification of Google Trends research deliverables for petsandpurpose.net
"""

import os
import re
import json
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
TOP10_FILE = ROOT / "reports" / "TRENDS_SUMMARY_TOP10.md"
IDEAS_FILE = ROOT / "reports" / "BLOG_POST_IDEAS.md"
RAW_DIR = ROOT / "data" / "raw"
DATA_DIR = ROOT / "data"
LOG_FILE = RAW_DIR / "logs" / "scrape_log.jsonl"
SITE_INV_FILE = ROOT / "site_inventory.json"
EXISTING_TOPICS_FILE = DATA_DIR / "processed" / "existing_site_topics.json"

ALLOWED_BOARDS = {
    "Pet Friendly Home Design",
    "New Pet Owner Tips",
    "Cat Behavior Problems",
    "Cat Litter Box Solutions",
    "Puppy Training Tips",
    "Homemade Dog Treat Recipes",
    "Reactive Dog Training",
    "Cat Enrichment Ideas",
}


def run_checks():
    print("=" * 60)
    print("RUNNING EXHAUSTIVE DELIVERABLE & DATA GROUNDING CHECKS")
    print("=" * 60)

    # 1. Verify Site Inventory
    assert SITE_INV_FILE.exists(), f"site_inventory.json missing at root {SITE_INV_FILE}"
    site_inv_data = json.loads(SITE_INV_FILE.read_text(encoding="utf-8"))
    assert site_inv_data.get("site") == "petsandpurpose.net"
    assert "posts" in site_inv_data
    print(f"[PASS] site_inventory.json present at root with {len(site_inv_data['posts'])} posts.")

    # 2. Verify Scrape Log
    assert LOG_FILE.exists(), f"Log file missing: {LOG_FILE}"
    log_lines = [json.loads(line) for line in LOG_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"[PASS] scrape_log.jsonl loaded with {len(log_lines)} entries.")

    previous_dt = None
    for idx, entry in enumerate(log_lines, start=1):
        assert entry["delay_before_seconds"] >= 5.0, f"Line {idx} delay < 5.0s: {entry['delay_before_seconds']}"
        assert "test.google.com" not in entry.get("url", ""), f"Line {idx} contains test URL"
        assert "verification harness" not in entry.get("note", "").lower(), f"Line {idx} contains verification harness entry"
        current_dt = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00"))
        if previous_dt is not None:
            assert current_dt >= previous_dt, f"Line {idx} chronological inversion!"
        previous_dt = current_dt
    print(f"[PASS] scrape_log.jsonl 100% monotonic, zero self-test entries, all delays >= 5.0s.")

    # 3. Index all authentic raw data queries
    raw_queries = set()
    raw_files = list(RAW_DIR.rglob("*.json")) + list(DATA_DIR.glob("*.json"))
    for rf in raw_files:
        try:
            content = json.loads(rf.read_text(encoding="utf-8"))
        except Exception:
            continue

        def _extract(obj):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if k in ["query", "title", "keyword", "topic_title", "name", "query_or_category"]:
                        if isinstance(v, str):
                            raw_queries.add(v.lower().strip())
                    _extract(v)
            elif isinstance(obj, list):
                for item in obj:
                    if isinstance(item, str):
                        raw_queries.add(item.lower().strip())
                    _extract(item)
        _extract(content)

    print(f"[PASS] Indexed {len(raw_queries)} distinct queries from {len(raw_files)} raw data files.")

    # 4. Check Top 10 Summary
    assert TOP10_FILE.exists(), f"TOP10 file missing: {TOP10_FILE}"
    top10_text = TOP10_FILE.read_text(encoding="utf-8")
    top10_matches = re.findall(r"\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]+)\|", top10_text)
    assert len(top10_matches) == 10, f"Expected exactly 10 rows in Top 10, found {len(top10_matches)}"

    for rank, kw, src, metric, direction, ts in top10_matches:
        kw_clean = kw.lower().strip()
        assert kw_clean in raw_queries, f"Top 10 keyword '{kw}' not grounded in raw data!"
    print(f"[PASS] All 10 Top 10 keywords 100% grounded in authentic raw data.")

    # 5. Check Blog Post Ideas
    assert IDEAS_FILE.exists(), f"Ideas file missing: {IDEAS_FILE}"
    ideas_text = IDEAS_FILE.read_text(encoding="utf-8")
    idea_sections = re.split(r"###\s+Idea\s+\d+", ideas_text)[1:]
    assert len(idea_sections) == 5, f"Expected 5 blog proposals, found {len(idea_sections)}"

    cat_count = 0
    dog_count = 0
    all_proposal_keywords = []

    for idx, sec in enumerate(idea_sections, start=1):
        # Pet
        m_pet = re.search(r"2\.\s+\*\*Pet\*\*:\s*(\w+)", sec)
        assert m_pet, f"Idea {idx} missing Pet field"
        pet = m_pet.group(1).lower()
        if pet == "cat":
            cat_count += 1
        elif pet == "dog":
            dog_count += 1
        else:
            raise AssertionError(f"Idea {idx} invalid pet: {pet}")

        # Focus keyword
        m_fkw = re.search(r"-\s+\*\*Focus Keyword\*\*:\s*`([^`]+)`", sec)
        assert m_fkw, f"Idea {idx} missing Focus Keyword"
        fkw = m_fkw.group(1).strip()
        assert fkw.lower() in raw_queries, f"Idea {idx} Focus Keyword '{fkw}' not grounded in raw data!"
        all_proposal_keywords.append(fkw)

        # Secondary keywords
        m_skw = re.search(r"-\s+\*\*Secondary Keywords\*\*:\s*([^\n]+)", sec)
        assert m_skw, f"Idea {idx} missing Secondary Keywords"
        skws = re.findall(r"`([^`]+)`", m_skw.group(1))
        assert 3 <= len(skws) <= 5, f"Idea {idx} expected 3-5 secondary keywords, got {len(skws)}"
        for skw in skws:
            assert skw.lower() in raw_queries, f"Idea {idx} Secondary Keyword '{skw}' not grounded in raw data!"
            all_proposal_keywords.append(skw)

        # Pinterest board
        m_board = re.search(r"7\.\s+\*\*Best Matching Pinterest Board\*\*:\s*`([^`]+)`", sec)
        assert m_board, f"Idea {idx} missing Pinterest Board"
        board = m_board.group(1).strip()
        assert board in ALLOWED_BOARDS, f"Idea {idx} Pinterest Board '{board}' not in allowed boards!"

        # Mandatory fields
        for field in ["Working Blog Title", "Trend Evidence", "Search Intent", "Why Now", "Priority"]:
            assert field in sec, f"Idea {idx} missing mandatory field '{field}'"

    assert cat_count >= 2 and dog_count >= 2, f"Species balance requirement failed: Cats={cat_count}, Dogs={dog_count}"
    print(f"[PASS] 5 Blog Post Ideas verified: {cat_count} Cats, {dog_count} Dogs (species balance satisfied).")
    print(f"[PASS] All 5 focus keywords and all secondary keywords ({len(all_proposal_keywords)} total) 100% grounded.")
    print(f"[PASS] All Pinterest boards strictly match allowed 8 boards.")

    # 6. Check Site topics bypass
    existing_data = json.loads(EXISTING_TOPICS_FILE.read_text(encoding="utf-8"))
    blacklist = [b.lower().strip() for b in existing_data.get("blacklist_keywords", [])]
    published = [p["slug"].replace("-", " ").lower().strip() for p in existing_data.get("published_articles", [])]
    drafts = [d["slug"].replace("-", " ").lower().strip() for d in existing_data.get("templated_or_draft_placeholders", [])]

    for kw in all_proposal_keywords:
        kw_norm = kw.lower().strip()
        for b in blacklist:
            assert b not in kw_norm and kw_norm not in b, f"Collision with blacklist '{b}': '{kw_norm}'"
        for p in published:
            assert p not in kw_norm and kw_norm not in p, f"Collision with published slug '{p}': '{kw_norm}'"
        for d in drafts:
            assert d not in kw_norm and kw_norm not in d, f"Collision with draft slug '{d}': '{kw_norm}'"
    print(f"[PASS] Zero collision with site blacklist, published posts, or upcoming drafts.")

    print("=" * 60)
    print("ALL 6 VERIFICATION CHECKS PASSED WITH ZERO ERRORS!")
    print("=" * 60)
    return True


if __name__ == "__main__":
    run_checks()
