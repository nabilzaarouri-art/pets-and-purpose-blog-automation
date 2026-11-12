"""
tests/test_deliverables.py
Automated Unit Tests & Quality Assurance Suite for Milestone 4: Content Strategy & Deliverables

Verifies:
1. TRENDS_SUMMARY_TOP10.md exists and contains exactly 10 rows with all required columns:
   - Rank, Keyword, Source (Trending Now / Explore / Related queries), Metric Type (Rising or Top),
     Trend Direction (rising / seasonal / flat), Scrape Date & Time (UTC).
2. Species balance in Top 10 table (balanced cat/dog representation).
3. Comprehensive representation across Source A, Source B, and Source C.
4. Complete grounding of all Top 10 keywords in filtered trends and authentic raw datasets.
5. BLOG_POST_IDEAS.md exists and contains exactly 5 production blog post proposals.
6. Species distribution in proposals meets >=2 cat and >=2 dog requirement.
7. All 9 mandatory fields are present, populated, and valid for every idea.
8. Allowed Pinterest boards strictly match the 8 permitted boards.
9. Zero duplication with petsandpurpose.net published articles, drafts, and blacklist keywords.
10. Grounding in verified trend data: ALL focus keywords AND ALL secondary keywords across all 5 blog proposals
    exist in filtered_trends.json and raw datasets in data/raw/.
"""

import os
import sys
import re
import json
import pytest
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
REPORTS_DIR = PROJECT_ROOT / "reports"
DATA_DIR = PROJECT_ROOT / "data"
PROCESSED_DIR = DATA_DIR / "processed"
RAW_DIR = DATA_DIR / "raw"

TOP10_FILE = REPORTS_DIR / "TRENDS_SUMMARY_TOP10.md"
IDEAS_FILE = REPORTS_DIR / "BLOG_POST_IDEAS.md"
FILTERED_FILE = PROCESSED_DIR / "filtered_trends.json"
SITE_TOPICS_FILE = PROCESSED_DIR / "existing_site_topics.json"

ALLOWED_PINTEREST_BOARDS = {
    "Pet Friendly Home Design",
    "New Pet Owner Tips",
    "Cat Behavior Problems",
    "Cat Litter Box Solutions",
    "Puppy Training Tips",
    "Homemade Dog Treat Recipes",
    "Reactive Dog Training",
    "Cat Enrichment Ideas"
}

ALLOWED_PRIORITIES = {"High", "Medium", "Low"}
ALLOWED_INTENTS = {"informational", "how-to", "list", "problem-solving"}
ALLOWED_DIRECTIONS = {"rising", "seasonal", "flat"}


@pytest.fixture(scope="module")
def top10_content():
    assert TOP10_FILE.exists(), f"Missing deliverable report: {TOP10_FILE}"
    with open(TOP10_FILE, "r", encoding="utf-8") as f:
        return f.read()


@pytest.fixture(scope="module")
def ideas_content():
    assert IDEAS_FILE.exists(), f"Missing deliverable report: {IDEAS_FILE}"
    with open(IDEAS_FILE, "r", encoding="utf-8") as f:
        return f.read()


@pytest.fixture(scope="module")
def site_inventory():
    assert SITE_TOPICS_FILE.exists(), f"Missing site inventory: {SITE_TOPICS_FILE}"
    with open(SITE_TOPICS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def filtered_trends():
    assert FILTERED_FILE.exists(), f"Missing filtered trends: {FILTERED_FILE}"
    with open(FILTERED_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def raw_dataset_queries():
    """Extracts all authentic queries, keywords, and topics across all raw JSON files in data/raw/."""
    assert RAW_DIR.exists(), f"Missing raw directory: {RAW_DIR}"
    raw_files = list(RAW_DIR.rglob("*.json"))
    assert len(raw_files) > 0, "No raw JSON artifacts found in data/raw/"
    
    extracted_queries = set()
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
                            extracted_queries.add(v.lower().strip())
                    _extract(v)
            elif isinstance(obj, list):
                for it in obj:
                    if isinstance(it, str):
                        extracted_queries.add(it.lower().strip())
                    _extract(it)
        _extract(content)
        
    return extracted_queries


def parse_top10_table(content: str):
    """Parses the markdown table from TRENDS_SUMMARY_TOP10.md into structured rows."""
    table_lines = []
    in_table = False
    for line in content.splitlines():
        line_clean = line.strip()
        if line_clean.startswith("|") and line_clean.endswith("|"):
            if "Rank" in line_clean and "Keyword" in line_clean:
                in_table = True
                table_lines.append(line_clean)
            elif in_table:
                if re.match(r"^\|(?:\s*:?-+:?\s*\|)+$", line_clean):
                    continue  # Separator line
                table_lines.append(line_clean)
        else:
            if in_table and table_lines:
                break

    assert len(table_lines) >= 2, f"Could not locate valid Markdown table in content (found {len(table_lines)} lines)"
    header_line = table_lines[0]
    headers = [h.strip() for h in header_line.strip("|").split("|")]

    rows = []
    for line in table_lines[1:]:
        cells = [c.strip() for c in line.strip("|").split("|")]
        assert len(cells) == len(headers), f"Row cells {cells} do not match header length {len(headers)}"
        row_dict = dict(zip(headers, cells))
        rows.append(row_dict)

    return headers, rows


def parse_blog_ideas(content: str):
    """Parses BLOG_POST_IDEAS.md into structured dictionaries per proposal."""
    sections = re.split(r"###\s+Idea\s+\d+", content)
    ideas = []
    for sec in sections[1:]:
        idea = {}
        # 1. Working blog title
        m_title = re.search(r"1\.\s+\*\*Working Blog Title\*\*:\s*(.+)", sec)
        if m_title:
            idea["title"] = m_title.group(1).strip()

        # 2. Pet
        m_pet = re.search(r"2\.\s+\*\*Pet\*\*:\s*(.+)", sec)
        if m_pet:
            idea["pet"] = m_pet.group(1).strip().lower()

        # 3. Focus keyword + secondary keywords
        m_fkw = re.search(r"-\s+\*\*Focus Keyword\*\*:\s*`?([^`\n]+)`?", sec)
        if m_fkw:
            idea["focus_keyword"] = m_fkw.group(1).strip()

        m_skw = re.search(r"-\s+\*\*Secondary Keywords\*\*:\s*(.+)", sec)
        if m_skw:
            skw_raw = m_skw.group(1)
            skws = re.findall(r"`([^`]+)`", skw_raw)
            if not skws:
                skws = [s.strip() for s in skw_raw.split(",") if s.strip()]
            idea["secondary_keywords"] = skws

        # 4. Trend evidence
        m_ev = re.search(r"4\.\s+\*\*Trend Evidence\*\*:\s*(.+)", sec)
        if m_ev:
            idea["trend_evidence"] = m_ev.group(1).strip()

        # 5. Search intent
        m_intent = re.search(r"5\.\s+\*\*Search Intent\*\*:\s*(.+)", sec)
        if m_intent:
            idea["search_intent"] = m_intent.group(1).strip().lower()

        # 6. Why now
        m_why = re.search(r"6\.\s+\*\*Why Now\*\*:\s*(.+)", sec)
        if m_why:
            idea["why_now"] = m_why.group(1).strip()

        # 7. Best matching Pinterest board
        m_board = re.search(r"7\.\s+\*\*Best Matching Pinterest Board\*\*:\s*`?([^`\n]+)`?", sec)
        if m_board:
            idea["pinterest_board"] = m_board.group(1).strip()

        # 8. Outline angle & guide offer
        m_outline = re.search(r"-\s+\*\*Outline Angle\*\*:\s*(.+)", sec)
        if m_outline:
            idea["outline_angle"] = m_outline.group(1).strip()

        m_guide = re.search(r"-\s+\*\*Educational Guide Offer\*\*:\s*(.+)", sec)
        if m_guide:
            idea["guide_offer"] = m_guide.group(1).strip()

        # 9. Priority
        m_prio = re.search(r"9\.\s+\*\*Priority\*\*:\s*(.+)", sec)
        if m_prio:
            idea["priority"] = m_prio.group(1).strip()

        ideas.append(idea)

    return ideas


class TestTop10SummaryDeliverable:
    """Validates TRENDS_SUMMARY_TOP10.md against all project constraints."""

    def test_file_exists_and_non_empty(self, top10_content):
        assert len(top10_content.strip()) > 500, "TRENDS_SUMMARY_TOP10.md is unexpectedly short."

    def test_top10_table_headers(self, top10_content):
        headers, rows = parse_top10_table(top10_content)
        header_text = " ".join(headers).lower()

        assert "rank" in header_text
        assert "keyword" in header_text
        assert "source" in header_text
        assert "metric type" in header_text or "type" in header_text
        assert "trend direction" in header_text
        assert "scrape" in header_text and ("date" in header_text or "time" in header_text or "timestamp" in header_text)

    def test_exactly_10_rows_in_top10_table(self, top10_content):
        headers, rows = parse_top10_table(top10_content)
        assert len(rows) == 10, f"Expected exactly 10 rows in Top 10 table, got {len(rows)}"

    def test_top10_table_row_data_integrity(self, top10_content):
        headers, rows = parse_top10_table(top10_content)
        rank_header = [h for h in headers if "rank" in h.lower()][0]
        kw_header = [h for h in headers if "keyword" in h.lower()][0]
        src_header = [h for h in headers if "source" in h.lower()][0]
        metric_header = [h for h in headers if "metric" in h.lower() or "type" in h.lower()][0]
        dir_header = [h for h in headers if "direction" in h.lower()][0]
        ts_header = [h for h in headers if "scrape" in h.lower()][0]

        ranks_seen = []
        keywords_seen = set()

        for idx, row in enumerate(rows, start=1):
            rank_val = int(row[rank_header])
            ranks_seen.append(rank_val)
            assert rank_val == idx, f"Rank order mismatch at row {idx}: got {rank_val}"

            kw_val = row[kw_header].strip("`").strip()
            assert len(kw_val) > 0, f"Row {idx} keyword is empty"
            keywords_seen.add(kw_val.lower())

            src_val = row[src_header]
            assert len(src_val) > 0, f"Row {idx} source is empty"

            metric_val = row[metric_header]
            assert any(m in metric_val.lower() for m in ["rising", "top"]), \
                f"Row {idx} metric '{metric_val}' does not indicate Rising or Top"

            dir_val = row[dir_header].lower()
            assert any(d in dir_val for d in ALLOWED_DIRECTIONS), \
                f"Row {idx} trend direction '{dir_val}' not in allowed directions {ALLOWED_DIRECTIONS}"

            ts_val = row[ts_header]
            dt = datetime.fromisoformat(ts_val.replace("Z", "+00:00"))
            assert dt.year >= 2026, f"Row {idx} timestamp year is invalid: {dt}"

        assert len(keywords_seen) == 10, f"Expected 10 unique keywords, got {len(keywords_seen)}"

    def test_top10_keywords_grounded_in_filtered_and_raw_data(self, top10_content, filtered_trends, raw_dataset_queries):
        """Verifies that every keyword in TRENDS_SUMMARY_TOP10.md exists in filtered_trends.json and raw datasets."""
        headers, rows = parse_top10_table(top10_content)
        kw_header = [h for h in headers if "keyword" in h.lower()][0]
        scraped_keywords = {item["keyword"].lower().strip() for item in filtered_trends}

        for r in rows:
            kw = r[kw_header].strip("`").strip().lower()
            rank = r.get("Rank", "?")
            assert kw in scraped_keywords, \
                f"Top 10 Rank {rank} keyword '{kw}' was not found in filtered_trends.json!"
            assert kw in raw_dataset_queries, \
                f"Top 10 Rank {rank} keyword '{kw}' was not found in any authentic raw dataset under data/raw/!"

    def test_source_representation(self, top10_content):
        """Verifies that trends across Source A, B, and C are genuinely represented."""
        headers, rows = parse_top10_table(top10_content)
        src_header = [h for h in headers if "source" in h.lower()][0]

        all_sources = " ".join(r[src_header] for r in rows)
        assert "Source A" in all_sources, "Top 10 table missing Source A representation"
        assert "Source B" in all_sources, "Top 10 table missing Source B representation"
        assert "Source C" in all_sources, "Top 10 table missing Source C representation"

    def test_species_balance_in_top10(self, top10_content):
        """Verifies balanced representation of cat and dog trends in Top 10."""
        headers, rows = parse_top10_table(top10_content)
        kw_header = [h for h in headers if "keyword" in h.lower()][0]
        src_header = [h for h in headers if "source" in h.lower()][0]

        cat_count = 0
        dog_count = 0
        for r in rows:
            text = (r[kw_header] + " " + r[src_header]).lower()
            is_cat = any(term in text for term in ["cat", "feline", "litter"])
            is_dog = any(term in text for term in ["dog", "puppy", "canine"])
            if is_cat and not is_dog:
                cat_count += 1
            elif is_dog and not is_cat:
                dog_count += 1
            elif is_cat and is_dog:
                cat_count += 1
                dog_count += 1

        assert cat_count >= 4, f"Insufficient cat topics in Top 10 table: {cat_count} (expected >=4)"
        assert dog_count >= 4, f"Insufficient dog topics in Top 10 table: {dog_count} (expected >=4)"


class TestBlogPostIdeasDeliverable:
    """Validates BLOG_POST_IDEAS.md against all project constraints."""

    def test_file_exists_and_non_empty(self, ideas_content):
        assert len(ideas_content.strip()) > 1000, "BLOG_POST_IDEAS.md is unexpectedly short."

    def test_exactly_5_blog_post_ideas(self, ideas_content):
        ideas = parse_blog_ideas(ideas_content)
        assert len(ideas) == 5, f"Expected exactly 5 blog post ideas, got {len(ideas)}"

    def test_species_distribution_at_least_2_cat_and_2_dog(self, ideas_content):
        ideas = parse_blog_ideas(ideas_content)
        cat_count = sum(1 for p in ideas if p.get("pet") == "cat")
        dog_count = sum(1 for p in ideas if p.get("pet") == "dog")

        assert cat_count >= 2, f"Expected at least 2 cat proposals, found {cat_count}"
        assert dog_count >= 2, f"Expected at least 2 dog proposals, found {dog_count}"
        assert cat_count + dog_count == 5, f"Total species count must equal 5 (got {cat_count + dog_count})"

    def test_all_9_mandatory_fields_present_and_non_empty(self, ideas_content):
        ideas = parse_blog_ideas(ideas_content)
        mandatory_fields = [
            "title",
            "pet",
            "focus_keyword",
            "secondary_keywords",
            "trend_evidence",
            "search_intent",
            "why_now",
            "pinterest_board",
            "outline_angle",
            "guide_offer",
            "priority"
        ]

        for idx, idea in enumerate(ideas, start=1):
            for field in mandatory_fields:
                assert field in idea, f"Idea #{idx} is missing mandatory field '{field}'"
                val = idea[field]
                if isinstance(val, list):
                    assert len(val) >= 3, f"Idea #{idx} field '{field}' must have at least 3 items (got {len(val)})"
                elif isinstance(val, str):
                    assert len(val.strip()) > 0, f"Idea #{idx} field '{field}' is empty"

    def test_secondary_keywords_count_between_3_and_5(self, ideas_content):
        ideas = parse_blog_ideas(ideas_content)
        for idx, idea in enumerate(ideas, start=1):
            sec_kws = idea.get("secondary_keywords", [])
            assert 3 <= len(sec_kws) <= 5, \
                f"Idea #{idx} has {len(sec_kws)} secondary keywords (must be between 3 and 5): {sec_kws}"

    def test_pinterest_boards_strictly_match_allowed_list(self, ideas_content):
        ideas = parse_blog_ideas(ideas_content)
        for idx, idea in enumerate(ideas, start=1):
            board = idea.get("pinterest_board")
            assert board in ALLOWED_PINTEREST_BOARDS, \
                f"Idea #{idx} Pinterest board '{board}' is NOT in allowed list: {ALLOWED_PINTEREST_BOARDS}"

    def test_search_intent_validity(self, ideas_content):
        ideas = parse_blog_ideas(ideas_content)
        for idx, idea in enumerate(ideas, start=1):
            intent = idea.get("search_intent", "")
            assert any(allowed in intent for allowed in ALLOWED_INTENTS), \
                f"Idea #{idx} search intent '{intent}' does not contain an allowed intent: {ALLOWED_INTENTS}"

    def test_priority_validity(self, ideas_content):
        ideas = parse_blog_ideas(ideas_content)
        for idx, idea in enumerate(ideas, start=1):
            prio = idea.get("priority", "")
            assert prio in ALLOWED_PRIORITIES, \
                f"Idea #{idx} priority '{prio}' not in allowed set {ALLOWED_PRIORITIES}"

    def test_titles_are_human_and_not_spammy(self, ideas_content):
        ideas = parse_blog_ideas(ideas_content)
        spam_indicators = [r"\bclick here\b", r"\byou won't believe\b", r"\bshocking\b", r"\bsecret hack\b", r"!!!"]
        for idx, idea in enumerate(ideas, start=1):
            title = idea.get("title", "")
            assert len(title) > 20, f"Idea #{idx} title is too short: '{title}'"
            assert len(title) < 120, f"Idea #{idx} title is overly long: '{title}'"
            for indicator in spam_indicators:
                assert not re.search(indicator, title, re.IGNORECASE), \
                    f"Idea #{idx} title contains clickbait pattern '{indicator}': '{title}'"


class TestGroundedInTrendData:
    """Verifies that ALL proposal keywords (focus AND secondary) are genuinely grounded in both filtered trends and raw datasets."""

    def test_focus_keywords_exist_in_scraped_trends_and_raw_data(self, ideas_content, filtered_trends, raw_dataset_queries):
        ideas = parse_blog_ideas(ideas_content)
        scraped_keywords = {item["keyword"].lower().strip() for item in filtered_trends}

        for idx, idea in enumerate(ideas, start=1):
            fkw = idea.get("focus_keyword", "").lower().strip()
            assert len(fkw) > 0, f"Idea #{idx} focus keyword is empty"
            
            # 1. Must exist in data/processed/filtered_trends.json
            assert fkw in scraped_keywords, \
                f"Idea #{idx} focus keyword '{fkw}' was not found in filtered trend data!"
                
            # 2. Must exist in authentic data/raw/ datasets (zero hallucinated data)
            assert fkw in raw_dataset_queries, \
                f"Idea #{idx} focus keyword '{fkw}' was not found in any authentic raw dataset under data/raw/!"

    def test_secondary_keywords_exist_in_scraped_trends_and_raw_data(self, ideas_content, filtered_trends, raw_dataset_queries):
        ideas = parse_blog_ideas(ideas_content)
        scraped_keywords = {item["keyword"].lower().strip() for item in filtered_trends}

        for idx, idea in enumerate(ideas, start=1):
            sec_kws = idea.get("secondary_keywords", [])
            assert 3 <= len(sec_kws) <= 5, \
                f"Idea #{idx} has {len(sec_kws)} secondary keywords (expected 3 to 5)"

            for skw in sec_kws:
                skw_clean = skw.lower().strip()
                assert len(skw_clean) > 0, f"Idea #{idx} contains an empty secondary keyword"
                
                # 1. Must exist in data/processed/filtered_trends.json
                assert skw_clean in scraped_keywords, \
                    f"Idea #{idx} secondary keyword '{skw_clean}' was not found in filtered trend data!"
                    
                # 2. Must exist in authentic data/raw/ datasets (zero hallucinated data)
                assert skw_clean in raw_dataset_queries, \
                    f"Idea #{idx} secondary keyword '{skw_clean}' was not found in any authentic raw dataset under data/raw/!"


class TestSiteDeduplication:
    """Verifies complete deduplication against petsandpurpose.net published articles and drafts."""

    def test_zero_collision_with_blacklist_keywords(self, ideas_content, site_inventory):
        ideas = parse_blog_ideas(ideas_content)
        blacklist = [b.lower().strip() for b in site_inventory.get("blacklist_keywords", [])]

        for idx, idea in enumerate(ideas, start=1):
            title_lower = idea["title"].lower()
            fkw_lower = idea["focus_keyword"].lower()
            for bkw in blacklist:
                assert bkw not in title_lower, \
                    f"Idea #{idx} title '{idea['title']}' collides with site blacklist keyword: '{bkw}'"
                assert bkw not in fkw_lower, \
                    f"Idea #{idx} focus keyword '{idea['focus_keyword']}' collides with blacklist keyword: '{bkw}'"

    def test_zero_collision_with_published_articles(self, ideas_content, site_inventory):
        ideas = parse_blog_ideas(ideas_content)
        published_posts = site_inventory.get("published_articles", [])

        disallowed_themes = [
            ("first time dog", "First-Time Dog Owner Guide"),
            ("first time cat", "First-Time Cat Owner Guide"),
            ("catio", "How to Build a Catio"),
            ("pet-friendly home design", "Pet-Friendly Home Design"),
            ("pet friendly home design", "Pet-Friendly Home Design"),
        ]

        for idx, idea in enumerate(ideas, start=1):
            title_lower = idea["title"].lower()
            fkw_lower = idea["focus_keyword"].lower()
            for theme, source_post in disallowed_themes:
                assert theme not in title_lower, \
                    f"Idea #{idx} title duplicates published article theme '{source_post}': '{idea['title']}'"
                assert theme not in fkw_lower, \
                    f"Idea #{idx} focus keyword duplicates published article theme '{source_post}': '{idea['focus_keyword']}'"

    def test_zero_collision_with_templated_drafts(self, ideas_content, site_inventory):
        ideas = parse_blog_ideas(ideas_content)
        drafts = [d["slug"].replace("-", " ").lower() for d in site_inventory.get("templated_or_draft_placeholders", [])]

        for idx, idea in enumerate(ideas, start=1):
            title_lower = idea["title"].lower()
            for draft in drafts:
                assert draft not in title_lower, \
                    f"Idea #{idx} title collides with site draft: '{draft}'"
