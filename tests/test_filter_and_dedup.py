"""
tests/test_filter_and_dedup.py
Automated Quality Assurance & Verification Suite for Milestone 3
Google Trends Data Filtering, Quality Assurance & Deduplication Pipeline

Verifies:
1. Presence, accessibility, and non-emptiness of data/processed/filtered_trends.json
2. Strict adherence to PROJECT.md schema contract
3. Zero non-pet topics (no horses, reptiles, fish, birds, wildlife, livestock, or human navigation)
4. Zero celebrity gossip, pop-culture news, and unsupported medical diagnosis advice
5. Zero duplicate topics matching petsandpurpose.net published articles, drafts, or blacklisted keywords
6. Balanced representation of both cat and dog topics
7. Accurate trend direction and seasonality classifications (winter, holidays, Thanksgiving, cold weather, gifts)
8. Absolute uniqueness (zero duplicate keywords) in final output
"""

import os
import sys
import json
import re
import unittest
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
DATA_DIR = PROJECT_ROOT / "data"
PROCESSED_DIR = DATA_DIR / "processed"
FILTERED_FILE = PROCESSED_DIR / "filtered_trends.json"
SITE_TOPICS_FILE = PROCESSED_DIR / "existing_site_topics.json"
if not SITE_TOPICS_FILE.exists():
    SITE_TOPICS_FILE = PROJECT_ROOT / ".agents/teamwork/explorer_survey_3/existing_site_topics.json"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


class TestFilterAndDedupArtifacts(unittest.TestCase):
    """Validates the output file existence, size, and basic integrity."""

    @classmethod
    def setUpClass(cls):
        cls.assertTrue(
            FILTERED_FILE.exists(),
            f"Expected processed output file does not exist at: {FILTERED_FILE}"
        )
        with open(FILTERED_FILE, "r", encoding="utf-8") as f:
            cls.data = json.load(f)

    @classmethod
    def assertTrue(cls, expr, msg=None):
        if not expr:
            raise AssertionError(msg or "Condition was False")

    def test_file_exists_and_is_non_empty(self):
        """Verifies filtered_trends.json is populated with substantial genuine records."""
        self.assertIsInstance(self.data, list)
        self.assertGreater(
            len(self.data),
            100,
            f"Filtered trends dataset is unexpectedly small ({len(self.data)} records; expected >100)"
        )


class TestSchemaContractCompliance(unittest.TestCase):
    """Verifies strict adherence to the PROJECT.md Filtered Data Contract."""

    @classmethod
    def setUpClass(cls):
        with open(FILTERED_FILE, "r", encoding="utf-8") as f:
            cls.data = json.load(f)

    def test_all_records_contain_mandatory_fields(self):
        """Verifies every single record has all 8 fields specified in PROJECT.md."""
        mandatory_fields = {
            "keyword",
            "pet_type",
            "source",
            "metric_type",
            "trend_direction",
            "seasonality_notes",
            "search_intent",
            "scrape_timestamp"
        }
        for idx, item in enumerate(self.data):
            missing = mandatory_fields - set(item.keys())
            self.assertEqual(
                len(missing),
                0,
                f"Record #{idx} ({item.get('keyword')}) is missing mandatory fields: {missing}"
            )

    def test_field_types_and_allowed_values(self):
        """Verifies data types and constrained enum values for each field."""
        allowed_pet_types = {"cat", "dog"}
        allowed_metric_types = {"rising", "top"}
        allowed_trend_directions = {"rising", "flat", "seasonal"}
        allowed_search_intents = {"how-to", "problem-solving", "informational", "commercial"}

        for idx, item in enumerate(self.data):
            kw = item["keyword"]
            self.assertIsInstance(kw, str, f"Record #{idx} keyword is not string")
            self.assertTrue(len(kw.strip()) > 0, f"Record #{idx} keyword is empty")

            pet = item["pet_type"]
            self.assertIn(
                pet,
                allowed_pet_types,
                f"Record #{idx} ({kw}) has invalid pet_type: '{pet}' (must be 'cat' or 'dog')"
            )

            src = item["source"]
            self.assertIsInstance(src, str, f"Record #{idx} source is not string")
            self.assertTrue(len(src.strip()) > 0, f"Record #{idx} source is empty")

            metric = item["metric_type"]
            self.assertIn(
                metric,
                allowed_metric_types,
                f"Record #{idx} ({kw}) has invalid metric_type: '{metric}'"
            )

            direction = item["trend_direction"]
            self.assertIn(
                direction,
                allowed_trend_directions,
                f"Record #{idx} ({kw}) has invalid trend_direction: '{direction}'"
            )

            notes = item["seasonality_notes"]
            self.assertIsInstance(notes, str, f"Record #{idx} seasonality_notes is not string")
            self.assertTrue(len(notes.strip()) > 0, f"Record #{idx} seasonality_notes is empty")

            intent = item["search_intent"]
            self.assertIn(
                intent,
                allowed_search_intents,
                f"Record #{idx} ({kw}) has invalid search_intent: '{intent}'"
            )

            ts = item["scrape_timestamp"]
            self.assertIsInstance(ts, str, f"Record #{idx} scrape_timestamp is not string")
            try:
                datetime.fromisoformat(ts.replace("Z", "+00:00"))
            except ValueError:
                self.fail(f"Record #{idx} scrape_timestamp '{ts}' is not valid ISO 8601")


class TestExclusionAndQualityFilters(unittest.TestCase):
    """Verifies that non-pet species, gossip, and unsupported medical claims are eliminated."""

    @classmethod
    def setUpClass(cls):
        with open(FILTERED_FILE, "r", encoding="utf-8") as f:
            cls.data = json.load(f)

    def test_zero_excluded_animal_species(self):
        """Verifies no other animal species (horses, reptiles, fish, birds, wildlife, livestock) remain."""
        excluded_animals = [
            r"\bhorse\b", r"\bhorses\b", r"\bequine\b", r"\bpony\b",
            r"\breptile\b", r"\bsnake\b", r"\blizard\b", r"\bgecko\b", r"\bbearded dragon\b",
            r"\biguana\b", r"\bturtle\b", r"\btortoise\b",
            r"\bparrot\b", r"\bparakeet\b", r"\bcockatiel\b", r"\bcanary\b", r"\bfinch\b",
            r"\bhamster\b", r"\bguinea pig\b", r"\bferret\b", r"\bchinchilla\b", r"\bhedgehog\b",
            r"\bcattle\b", r"\bcow\b", r"\bbull\b", r"\bsheep\b", r"\bgoat\b", r"\bpig\b",
            r"\bswine\b", r"\balpaca\b", r"\bllama\b", r"\bspider\b", r"\btarantula\b"
        ]
        
        for item in self.data:
            kw = item["keyword"].lower()
            for anim in excluded_animals:
                match = re.search(anim, kw)
                self.assertIsNone(
                    match,
                    f"Found prohibited non-cat/dog animal species in keyword: '{kw}' (matched {anim})"
                )

    def test_zero_non_pet_navigation_or_real_estate(self):
        """Verifies no real estate rentals or general retail navigational queries remain."""
        prohibited_navigation = [
            r"\bfor rent\b", r"\bapartments\b", r"\bhouses for rent\b", r"\bhomes for sale\b",
            r"\bhomeless shelter\b", r"\blidl near me\b", r"\bwalmart near me\b",
            r"\bcheapest flights\b", r"\blaptop for work\b", r"\bhome 2 suites\b",
            r"\bhow to bake a cake\b", r"\bhow to make sushi\b", r"\boat flour\b",
            r"\bweed killer\b", r"\bremedy for ants\b", r"\bpure enrichment mistaire\b"
        ]
        
        for item in self.data:
            kw = item["keyword"].lower()
            for nav in prohibited_navigation:
                match = re.search(nav, kw)
                self.assertIsNone(
                    match,
                    f"Found prohibited non-pet navigational/real estate query: '{kw}' (matched {nav})"
                )

    def test_zero_celebrity_gossip(self):
        """Verifies no celebrity gossip, pop-culture news, or sensational gossip topics remain."""
        gossip_terms = [
            r"\btaylor swift\b", r"\bkardashian\b", r"\bviral video\b", r"\btiktok\b",
            r"\bgrammy\b", r"\boscar\b", r"\bnfl\b", r"\bnba\b", r"\bsuper bowl\b",
            r"\brochelle fleming\b", r"\bbills vikings\b", r"\bjosh allen\b",
            r"\bcelebrity\b", r"\bactor\b", r"\bactress\b"
        ]
        
        for item in self.data:
            kw = item["keyword"].lower()
            for g in gossip_terms:
                match = re.search(g, kw)
                self.assertIsNone(
                    match,
                    f"Found prohibited celebrity gossip in keyword: '{kw}' (matched {g})"
                )

    def test_zero_unsupported_medical_diagnosis_claims(self):
        """Verifies no dangerous DIY cure claims or unsupported home medical diagnosis advice remain."""
        dangerous_claims = [
            r"\bcure parvo\b", r"\bcure cancer\b", r"\bhome chemotherapy\b",
            r"\bprescribe.*at home\b", r"\bdiagnose.*at home\b", r"\bbleach for fleas\b",
            r"\btylenol for dog\b", r"\bibuprofen for cat\b"
        ]
        
        for item in self.data:
            kw = item["keyword"].lower()
            for dc in dangerous_claims:
                match = re.search(dc, kw)
                self.assertIsNone(
                    match,
                    f"Found unsupported medical claim in keyword: '{kw}' (matched {dc})"
                )


class TestSiteDeduplication(unittest.TestCase):
    """Verifies that no topics from petsandpurpose.net existing inventory or drafts are duplicated."""

    @classmethod
    def setUpClass(cls):
        with open(FILTERED_FILE, "r", encoding="utf-8") as f:
            cls.data = json.load(f)
        with open(SITE_TOPICS_FILE, "r", encoding="utf-8") as f:
            cls.site_data = json.load(f)

    def test_zero_duplicate_with_blacklist_keywords(self):
        """Verifies zero overlap with explicit blacklist keywords from existing_site_topics.json."""
        blacklist_kws = [kw.lower().strip() for kw in self.site_data.get("blacklist_keywords", [])]
        
        for item in self.data:
            kw = item["keyword"].lower()
            for bkw in blacklist_kws:
                self.assertNotIn(
                    bkw,
                    kw,
                    f"Keyword '{kw}' collides with site blacklist keyword: '{bkw}'"
                )

    def test_zero_duplicate_with_published_guides(self):
        """Verifies zero duplication with published guides (first-time guides, catios, pet home design)."""
        disallowed_themes = [
            ("first time dog", "First-time dog owner guide"),
            ("first-time dog", "First-time dog owner guide"),
            ("first time cat", "First-time cat owner guide"),
            ("first-time cat", "First-time cat owner guide"),
            ("how to build a catio", "Catio build guide"),
            ("diy catio", "DIY catio guide"),
            ("pet friendly home design", "Pet-friendly home design guide"),
            ("stylish home pet", "Stylish pet home guide")
        ]
        
        for item in self.data:
            kw = item["keyword"].lower()
            for phrase, guide_name in disallowed_themes:
                self.assertNotIn(
                    phrase,
                    kw,
                    f"Keyword '{kw}' duplicates published guide theme '{guide_name}'"
                )

    def test_zero_duplicate_with_templated_drafts(self):
        """Verifies zero collision with upcoming site draft topics."""
        draft_themes = [
            "why does my cat bite me gently",
            "why is my old dog panting at night",
            "dogs need hobbies",
            "busting dog food myths"
        ]
        
        for item in self.data:
            kw = item["keyword"].lower()
            for draft in draft_themes:
                self.assertNotIn(
                    draft,
                    kw,
                    f"Keyword '{kw}' collides with templated site draft: '{draft}'"
                )


class TestDatasetQualityAndBalance(unittest.TestCase):
    """Verifies dataset balance, seasonality presence, and uniqueness."""

    @classmethod
    def setUpClass(cls):
        with open(FILTERED_FILE, "r", encoding="utf-8") as f:
            cls.data = json.load(f)

    def test_balanced_cat_and_dog_distribution(self):
        """Verifies robust representation of both cat and dog topics (>=100 each)."""
        cats = [it for it in self.data if it["pet_type"] == "cat"]
        dogs = [it for it in self.data if it["pet_type"] == "dog"]

        self.assertGreaterEqual(
            len(cats),
            100,
            f"Insufficient cat topics in filtered dataset: {len(cats)} (expected >=100)"
        )
        self.assertGreaterEqual(
            len(dogs),
            100,
            f"Insufficient dog topics in filtered dataset: {len(dogs)} (expected >=100)"
        )

    def test_seasonality_and_velocity_representation(self):
        """Verifies presence of seasonal trends (winter, holidays, Thanksgiving, cold weather, gifts)."""
        seasonal_items = [it for it in self.data if it["trend_direction"] == "seasonal"]
        rising_items = [it for it in self.data if it["trend_direction"] == "rising"]

        self.assertGreaterEqual(
            len(seasonal_items),
            20,
            f"Insufficient seasonal items identified: {len(seasonal_items)} (expected >=20)"
        )
        self.assertGreaterEqual(
            len(rising_items),
            50,
            f"Insufficient rising items identified: {len(rising_items)} (expected >=50)"
        )

        # Check winter/Thanksgiving/holiday presence in seasonality notes
        winter_or_holiday_notes = [
            it for it in seasonal_items
            if any(term in it["seasonality_notes"].lower() for term in ["winter", "holiday", "thanksgiving", "cold weather", "gift"])
        ]
        self.assertGreaterEqual(
            len(winter_or_holiday_notes),
            len(seasonal_items) * 0.9,
            "Most seasonal items must clearly describe seasonal catalysts in seasonality_notes"
        )

    def test_deduplication_uniqueness(self):
        """Verifies that every keyword in the dataset is completely unique (zero duplicate queries)."""
        keywords = [it["keyword"].lower().strip() for it in self.data]
        unique_kws = set(keywords)
        
        self.assertEqual(
            len(keywords),
            len(unique_kws),
            f"Dataset contains duplicate keywords: {len(keywords)} total vs {len(unique_kws)} unique"
        )


if __name__ == "__main__":
    unittest.main()
