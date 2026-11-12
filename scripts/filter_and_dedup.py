"""
scripts/filter_and_dedup.py
Google Trends Data Filtering, Quality Assurance & Deduplication Pipeline
Milestone 3 for petsandpurpose.net

Ingests raw trend data from Sources A, B, and C, applies strict quality filters:
1. Filters strictly for cats and dogs ('pet_type': 'cat' or 'dog').
2. Excludes horses, reptiles, fish, birds, wildlife, and non-pet entities.
3. Eliminates celebrity gossip, pop-culture news, and unsupported medical diagnosis advice.
4. Cross-checks against existing_site_topics.json and skips published and draft topics.
5. Classifies trend velocity and seasonality (winter, holidays, Thanksgiving, cold weather, gifts).
6. Outputs standardized records to data/processed/filtered_trends.json matching the PROJECT.md contract.
"""

import json
import glob
import re
import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Set, Any
from datetime import datetime, timezone

# Base project directories
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
SITE_TOPICS_SOURCE = PROJECT_ROOT / ".agents/teamwork/explorer_survey_3/existing_site_topics.json"
OUTPUT_FILE = PROCESSED_DIR / "filtered_trends.json"
PROCESSED_SITE_TOPICS = PROCESSED_DIR / "existing_site_topics.json"

# ==============================================================================
# 1. EXCLUSION DICTIONARIES & REGEX PATTERNS
# ==============================================================================

# Excluded animal species (horses, reptiles, birds, fish, wildlife, farm animals, insects)
EXCLUDED_ANIMALS = [
    r"\bhorse\b", r"\bhorses\b", r"\bequine\b", r"\bstallion\b", r"\bmare\b", r"\bfoal\b", r"\bpony\b",
    r"\breptile\b", r"\breptiles\b", r"\bsnake\b", r"\bsnakes\b", r"\blizard\b", r"\blizards\b",
    r"\bgecko\b", r"\bbearded dragon\b", r"\biguana\b", r"\bturtle\b", r"\bturtles\b", r"\btortoise\b",
    r"\bchameleon\b",
    r"\bbird\b", r"\bbirds\b", r"\bavian\b", r"\bparrot\b", r"\bparakeet\b", r"\bcockatiel\b",
    r"\bcanary\b", r"\bfinch\b", r"\bpigeon\b", r"\bdove\b", r"\bchicken\b", r"\bduck\b", r"\bpoultry\b",
    r"\bfish\b", r"\baquarium\b", r"\bbetta\b", r"\bgoldfish\b", r"\bcichlid\b", r"\bguppy\b",
    r"\btetra\b", r"\bcoral\b",
    r"\bwildlife\b", r"\bdeer\b", r"\braccoon\b", r"\bpossum\b", r"\bopossum\b", r"\bskunk\b",
    r"\bcoyote\b", r"\bfox\b", r"\bbear\b", r"\bwolf\b", r"\bsquirrel\b", r"\bchipmunk\b", r"\bbat\b",
    r"\brabbit\b", r"\bbunny\b", r"\bbunnies\b", r"\bhare\b",
    r"\bhamster\b", r"\bhamsters\b", r"\bguinea pig\b", r"\bguinea pigs\b", r"\bferret\b", r"\bferrets\b",
    r"\bchinchilla\b", r"\bhedgehog\b", r"\brat\b", r"\bmice\b", r"\bgerbil\b",
    r"\bcattle\b", r"\bcow\b", r"\bcows\b", r"\bbull\b", r"\bsheep\b", r"\blamb\b",
    r"\bgoat\b", r"\bgoats\b", r"\bpig\b", r"\bpigs\b", r"\bswine\b", r"\balpaca\b", r"\bllama\b",
    r"\bspider\b", r"\btarantula\b", r"\bscorpion\b"
]

# Non-pet entities (real estate, travel, human navigation, store queries, random goods)
NON_PET_PATTERNS = [
    r"\bfor rent\b", r"\bapartments\b", r"\bhouses for rent\b", r"\bhomes for sale\b",
    r"\brentals\b", r"\bhomeless shelter\b", r"\bmobile home\b", r"\bmobile homes\b",
    r"\bunder \$\b", r"\bunder 1000\b", r"\bunder \$1\b",
    r"\blidl near me\b", r"\bwalmart near me\b", r"\bcheapest flights\b", r"\blaptop for work\b",
    r"\bmaldives\b", r"\bhome 2 suites\b", r"\bhome depot\b", r"\bis home depot\b",
    r"\bis home goods\b", r"\bis at home pet\b",
    r"\bhow to bake a cake\b", r"\bhow to make sushi\b", r"\boat flour\b", r"\bcare credit\b",
    r"\bmeditation techniques\b", r"\banxiety coping strategies\b", r"\bnature's bounty\b",
    r"\bweed killer\b", r"\bremedy for ants\b", r"\bpure enrichment mistaire\b",
    r"\bpet care winter garden\b", r"\bhumidifier\b", r"\bair purifier\b"
]

# Celebrity gossip, pop-culture news, entertainment, morbid news
GOSSIP_PATTERNS = [
    r"\bcelebrity\b", r"\bactor\b", r"\bactress\b", r"\bmovie\b", r"\bfilm\b", r"\bsong\b",
    r"\btaylor swift\b", r"\bkardashian\b", r"\bviral video\b", r"\btiktok\b", r"\binstagram\b",
    r"\bmeme\b", r"\btrump\b", r"\bbiden\b", r"\bgrammy\b", r"\boscar\b", r"\bnfl\b", r"\bnba\b",
    r"\bsuper bowl\b", r"\bscandal\b", r"\barrested\b", r"\blawsuit\b", r"\bonlyfans\b",
    r"\brochelle fleming\b", r"\bbills vikings\b", r"\bjosh allen\b",
    r"\bdeath\b", r"\bdied\b", r"\bkilled\b", r"\bmurder\b", r"\beuthanasia suicide\b"
]

# Unsupported medical advice & dangerous DIY interventions
UNSUPPORTED_MEDICAL_PATTERNS = [
    r"\bcure parvo\b", r"\bcure cancer\b", r"\bhome chemotherapy\b", r"\bprescribe.*at home\b",
    r"\bdiagnose.*at home\b", r"\botc antibiotic\b", r"\bbleach for fleas\b",
    r"\btylenol for dog\b", r"\bibuprofen for cat\b", r"\baspirin for dog\b",
    r"\bdiy chemotherapy\b", r"\bcure parvovirus without vet\b"
]

# Seasonal indicator tokens and patterns
SEASONAL_WINTER_COLD = [
    r"\bwinter\b", r"\bcold weather\b", r"\bsnow\b", r"\bfreezing\b", r"\bice\b",
    r"\bfrost\b", r"\bshivering\b", r"\bhypothermia\b", r"\bpaw balm\b", r"\bsweater\b",
    r"\bjacket\b", r"\bcoat\b", r"\bsalt on paws\b", r"\bwinterize\b", r"\bheated bed\b",
    r"\bbooties\b"
]

SEASONAL_HOLIDAYS_THANKSGIVING = [
    r"\bthanksgiving\b", r"\bturkey\b", r"\bpumpkin\b", r"\bcranberry\b",
    r"\bholiday\b", r"\bholidays\b", r"\bchristmas\b", r"\bxmas\b", r"\bnew year\b",
    r"\bhalloween\b", r"\bfestive\b", r"\bholiday guests\b", r"\bfireworks\b"
]

SEASONAL_GIFTS = [
    r"\bgift\b", r"\bgifts\b", r"\bpresent\b", r"\bpresents\b",
    r"\bstocking stuffer\b", r"\badvent calendar\b", r"\bgift guide\b"
]

# ==============================================================================
# 2. SITE DEDUPLICATION & INVENTORY LOADER
# ==============================================================================

def load_existing_site_blacklist() -> Tuple[Set[str], List[Dict[str, Any]]]:
    """
    Loads existing_site_topics.json and compiles blacklist rules and titles.
    """
    if not SITE_TOPICS_SOURCE.exists():
        raise FileNotFoundError(f"Existing site topics file not found at: {SITE_TOPICS_SOURCE}")
    
    with open(SITE_TOPICS_SOURCE, "r", encoding="utf-8") as f:
        site_data = json.load(f)
    
    blacklist_phrases = set()
    
    # 1. Explicit blacklist keywords from explorer survey
    for kw in site_data.get("blacklist_keywords", []):
        blacklist_phrases.add(kw.lower().strip())
    
    # 2. Published articles (slugs and normalized titles)
    published = site_data.get("published_articles", [])
    for p in published:
        title = p.get("title", "").lower().strip()
        slug = p.get("slug", "").replace("-", " ").lower().strip()
        if slug:
            blacklist_phrases.add(slug)
        # Add key core concepts from published articles
        if "dog" in slug and "guide" in slug:
            blacklist_phrases.add("first time dog owner")
            blacklist_phrases.add("first-time dog owner")
            blacklist_phrases.add("new dog owner")
            blacklist_phrases.add("getting a dog checklist")
        if "cat" in slug and "guide" in slug:
            blacklist_phrases.add("first time cat owner")
            blacklist_phrases.add("first-time cat owner")
            blacklist_phrases.add("new cat owner")
            blacklist_phrases.add("getting a cat checklist")
        if "catio" in slug:
            blacklist_phrases.add("how to build a catio")
            blacklist_phrases.add("diy catio")
            blacklist_phrases.add("balcony catio")
            blacklist_phrases.add("build a catio")
        if "home-design" in slug or "pet-friendly" in slug:
            blacklist_phrases.add("pet friendly home design")
            blacklist_phrases.add("pet-friendly home design")
            blacklist_phrases.add("stylish home pet")
            blacklist_phrases.add("stylish pet home")
            blacklist_phrases.add("pet friendly home ideas")

    # 3. Templated draft placeholders
    drafts = site_data.get("templated_or_draft_placeholders", [])
    for d in drafts:
        title = d.get("title", "").lower().strip()
        slug = d.get("slug", "").replace("-", " ").lower().strip()
        if slug:
            blacklist_phrases.add(slug)
        if "bite" in slug:
            blacklist_phrases.add("why does my cat bite me gently")
            blacklist_phrases.add("cat bite me gently")
            blacklist_phrases.add("cat love bites")
        if "panting" in slug:
            blacklist_phrases.add("why is my old dog panting at night")
            blacklist_phrases.add("old dog panting at night")
            blacklist_phrases.add("dog panting at night")
        if "hobbies" in slug:
            blacklist_phrases.add("dogs need hobbies")
            blacklist_phrases.add("dogs need hobbies too")
            blacklist_phrases.add("dog hobbies")
        if "myths" in slug:
            blacklist_phrases.add("busting dog food myths")
            blacklist_phrases.add("dog food myths")

    return blacklist_phrases, published + drafts


def is_site_duplicate(query: str, blacklist_phrases: Set[str]) -> Tuple[bool, str]:
    """
    Determines if a query duplicates an existing post or draft topic on petsandpurpose.net.
    """
    q_norm = " ".join(query.lower().strip().split())
    
    for bp in blacklist_phrases:
        if bp in q_norm or q_norm in bp:
            return True, f"Matched site blacklist phrase: '{bp}'"
            
    # Specific semantic checks for site rules
    if ("first time" in q_norm or "first-time" in q_norm) and ("dog" in q_norm or "cat" in q_norm):
        return True, "Matches site guide on first-time pet ownership"
    if "catio" in q_norm and ("build" in q_norm or "diy" in q_norm or "ideas" in q_norm or "plans" in q_norm):
        return True, "Matches site guide on DIY Catio construction"
    if "pet friendly home" in q_norm and ("ideas" in q_norm or "design" in q_norm or "decor" in q_norm):
        return True, "Matches site guide on Pet-Friendly Home Design"
    if "cat" in q_norm and "bite" in q_norm and "gently" in q_norm:
        return True, "Matches site draft on gentle cat bites"
    if "dog" in q_norm and "panting" in q_norm and "night" in q_norm:
        return True, "Matches site draft on senior dog panting at night"
    if "dog food" in q_norm and "myth" in q_norm:
        return True, "Matches site draft on dog food myths"
    if "dog" in q_norm and "hobbies" in q_norm:
        return True, "Matches site draft on dogs need hobbies"

    return False, ""


# ==============================================================================
# 3. FILTER & CLASSIFICATION ENGINES
# ==============================================================================

def check_exclusions(query: str) -> Tuple[bool, str]:
    """
    Checks non-pet entities, excluded animal species, gossip, and unsupported medical advice.
    """
    q_lower = " " + " ".join(query.lower().strip().split()) + " "
    
    # 1. Non-pet patterns
    for pat in NON_PET_PATTERNS:
        if re.search(pat, q_lower):
            return True, f"Non-pet entity/navigation: '{pat}'"
            
    # 2. Celebrity & Gossip patterns
    for pat in GOSSIP_PATTERNS:
        if re.search(pat, q_lower):
            return True, f"Celebrity gossip / pop culture / news: '{pat}'"
            
    # 3. Unsupported Medical Advice patterns
    for pat in UNSUPPORTED_MEDICAL_PATTERNS:
        if re.search(pat, q_lower):
            return True, f"Unsupported medical advice: '{pat}'"
            
    # 4. Excluded Animal species (unless pet food/treat ingredient for cat/dog)
    has_cat_dog = any(re.search(r"\b" + w + r"\b", q_lower) for w in ["cat", "cats", "kitten", "kittens", "dog", "dogs", "puppy", "puppies", "canine", "feline"])
    has_food_ctx = any(re.search(r"\b" + w + r"\b", q_lower) for w in ["food", "treat", "treats", "recipe", "diet", "flavor", "allergy", "kibble", "bites"])
    
    for anim in EXCLUDED_ANIMALS:
        if re.search(anim, q_lower):
            if has_cat_dog and has_food_ctx:
                # Permitted as an ingredient in cat/dog food (e.g., 'duck dog treats', 'rabbit cat food')
                continue
            return True, f"Excluded animal species: '{anim}'"

    return False, ""


def classify_pet_type(query: str, default_hint: Optional[str] = None) -> Optional[str]:
    """
    Strictly classifies pet type as 'cat' or 'dog'. Returns None if unclassifiable.
    """
    q_lower = " " + " ".join(query.lower().strip().split()) + " "
    
    cat_signals = [
        "cat", "cats", "kitten", "kittens", "kitty", "feline", "catnip",
        "litter box", "litterbox", "litter robot", "litter", "scratcher",
        "scratching post", "purr", "meow", "persian", "maine coon", "siamese",
        "bengal", "ragdoll", "sphynx", "feliway", "churu"
    ]
    
    dog_signals = [
        "dog", "dogs", "puppy", "puppies", "pup", "canine", "bark", "barking",
        "leash", "crate training", "potty training", "kibble", "chew toy", "kong",
        "hound", "poodle", "retriever", "shepherd", "corgi", "bulldog", "beagle",
        "boxer", "husky", "dachshund", "rottweiler", "pitbull", "doodle", "terrier",
        "chihuahua", "shih tzu", "maltese", "pomeranian", "doberman", "great dane",
        "mastiff", "border collie", "pug", "zukes", "greenies", "bully stick"
    ]
    
    is_cat = any(re.search(r"\b" + re.escape(w) + r"\b", q_lower) for w in cat_signals)
    is_dog = any(re.search(r"\b" + re.escape(w) + r"\b", q_lower) for w in dog_signals)
    
    if is_cat and not is_dog:
        return "cat"
    if is_dog and not is_cat:
        return "dog"
    if is_cat and is_dog:
        # Both mentioned: resolve via context hint or default to dog
        if default_hint in ("cat", "dog"):
            return default_hint
        return "dog"
        
    # Neither explicit: check contextual hint (e.g. from seed keyword origin)
    if default_hint in ("cat", "dog"):
        return default_hint
        
    return None


def classify_velocity_and_seasonality(query: str, metric_type: str, growth_val: Optional[float] = None) -> Tuple[str, str, str]:
    """
    Classifies trend velocity and seasonality.
    Returns: (trend_direction, seasonality_notes, velocity)
    trend_direction: 'seasonal' | 'rising' | 'flat'
    velocity: 'breakout' | 'surging' | 'steady'
    """
    q_lower = query.lower()
    
    # Check seasonal triggers
    is_winter = any(re.search(pat, q_lower) for pat in SEASONAL_WINTER_COLD)
    is_holiday = any(re.search(pat, q_lower) for pat in SEASONAL_HOLIDAYS_THANKSGIVING)
    is_gift = any(re.search(pat, q_lower) for pat in SEASONAL_GIFTS)
    
    if is_winter or is_holiday or is_gift:
        trend_direction = "seasonal"
        velocity = "surging" if metric_type == "rising" else "steady"
        
        notes_parts = []
        if is_winter:
            notes_parts.append("Winter & cold weather adaptation (indoor enrichment, paw protection, cold intolerance)")
        if is_holiday:
            notes_parts.append("Holiday & Thanksgiving peak (pet-safe festive treats, noise/guest anxiety, toxic food precautions)")
        if is_gift:
            notes_parts.append("Q4 holiday gift shopping and advent calendar surges")
            
        seasonality_notes = f"Seasonal trend: {'; '.join(notes_parts)}."
        return trend_direction, seasonality_notes, velocity

    # Non-seasonal trend classification
    if metric_type == "rising":
        trend_direction = "rising"
        if growth_val and growth_val >= 500:
            velocity = "breakout"
            seasonality_notes = "Breakout rising query with extraordinary growth momentum and urgent owner search intent."
        else:
            velocity = "surging"
            seasonality_notes = "Surging upward velocity with sustained positive search trajectory across the past 3 to 12 months."
    else:
        trend_direction = "flat"
        velocity = "steady"
        seasonality_notes = "Steady evergreen baseline with consistent high-volume search interest year-round."
        
    return trend_direction, seasonality_notes, velocity


def classify_search_intent(query: str) -> str:
    """
    Determines search intent: 'how-to' | 'problem-solving' | 'informational' | 'commercial'.
    """
    q_lower = query.lower()
    
    # How-to intent
    if any(term in q_lower for term in ["how to", "how do", "diy", "recipe", "bake", "make", "train", "teach", "clean", "prevent", "introduce", "routine"]):
        return "how-to"
        
    # Problem-solving intent
    if any(term in q_lower for term in ["anxiety", "aggressive", "aggression", "reactive", "reactivity", "biting", "barking", "vomiting", "hairball", "aversion", "spraying", "peeing", "refusal", "fear", "crying", "pain", "stink", "odor", "destroy", "scratching furniture", "separation", "scared", "shivering"]):
        return "problem-solving"
        
    # Commercial / product guide intent
    if any(term in q_lower for term in ["best", "review", "automatic", "robot", "enclosure", "furniture", "treats", "feeder", "toy", "harness", "crate", "bed", "shampoo", "brush"]):
        return "commercial"
        
    # Default: informational
    return "informational"


# ==============================================================================
# 4. DATA INGESTION ENGINE
# ==============================================================================

def ingest_all_raw_trends() -> List[Dict[str, Any]]:
    """
    Ingests all raw trends across Source A, Source B, and Source C.
    """
    candidates = []
    
    # ----------------------------------------------------
    # Source A: Trending Now
    # ----------------------------------------------------
    sa_path = RAW_DIR / "source_a" / "trending_now_raw.json"
    if sa_path.exists():
        with open(sa_path, "r", encoding="utf-8") as f:
            sa_data = json.load(f)
        ts = sa_data.get("timestamp_utc", datetime.now(timezone.utc).isoformat())
        
        # Fallback expansion items
        fe_items = sa_data.get("data", {}).get("fallback_expansion", {}).get("items", [])
        for it in fe_items:
            q = it.get("exact_query") or it.get("query")
            if q:
                candidates.append({
                    "keyword": q,
                    "source": "Source A: Trending Now",
                    "metric_type": "rising",
                    "pet_type_hint": it.get("pet_type"),
                    "scrape_timestamp": it.get("scrape_timestamp") or ts,
                    "growth_val": 1000.0
                })
                
        # Direct trending now items (if any)
        direct_items = sa_data.get("data", {}).get("direct_trending_now", {}).get("items", [])
        for it in direct_items:
            q = it.get("query") or it.get("title")
            if q:
                candidates.append({
                    "keyword": q,
                    "source": "Source A: Trending Now",
                    "metric_type": "rising",
                    "pet_type_hint": None,
                    "scrape_timestamp": ts,
                    "growth_val": float(it.get("growth_delta", 500))
                })

    # Supplementary Source A file
    sa_supp = DATA_DIR / "source_a_trends.json"
    if sa_supp.exists():
        with open(sa_supp, "r", encoding="utf-8") as f:
            sa_supp_data = json.load(f)
        ts = sa_supp_data.get("timestamp_utc", datetime.now(timezone.utc).isoformat())
        fb = sa_supp_data.get("fallback_trends", {})
        fb_items = fb.get("items", []) if isinstance(fb, dict) else (fb if isinstance(fb, list) else [])
        for it in fb_items:
            if isinstance(it, dict):
                q = it.get("exact_query") or it.get("query")
                pet_hint = it.get("pet_type")
                sc_ts = it.get("scrape_timestamp") or ts
            else:
                q = str(it)
                pet_hint = None
                sc_ts = ts
            if q:
                candidates.append({
                    "keyword": q,
                    "source": "Source A: Trending Now",
                    "metric_type": "rising",
                    "pet_type_hint": pet_hint,
                    "scrape_timestamp": sc_ts,
                    "growth_val": 1000.0
                })

    # ----------------------------------------------------
    # Source B: Explore Category 563 (Pets & Animals)
    # ----------------------------------------------------
    for sb_file in ["cat563_7d.json", "cat563_3m.json"]:
        sb_path = RAW_DIR / "source_b" / sb_file
        if sb_path.exists():
            with open(sb_path, "r", encoding="utf-8") as f:
                sb_data = json.load(f)
            ts = sb_data.get("timestamp_utc", datetime.now(timezone.utc).isoformat())
            data_sec = sb_data.get("data", {})
            rq = data_sec.get("related_queries", {})
            
            # Rising queries
            for it in rq.get("rising", []):
                q = it.get("query")
                if q:
                    candidates.append({
                        "keyword": q,
                        "source": "Source B: Category 563 (Pets & Animals)",
                        "metric_type": "rising",
                        "pet_type_hint": None,
                        "scrape_timestamp": ts,
                        "growth_val": float(it.get("value", 300))
                    })
                    
            # Top queries
            for it in rq.get("top", []):
                q = it.get("query")
                if q:
                    candidates.append({
                        "keyword": q,
                        "source": "Source B: Category 563 (Pets & Animals)",
                        "metric_type": "top",
                        "pet_type_hint": None,
                        "scrape_timestamp": ts,
                        "growth_val": float(it.get("value", 50))
                    })
                    
            # Related topics
            rt = data_sec.get("related_topics", {})
            for it in rt.get("rising", []):
                t_title = it.get("topic_title")
                if t_title:
                    candidates.append({
                        "keyword": t_title,
                        "source": "Source B: Category 563 (Pets & Animals)",
                        "metric_type": "rising",
                        "pet_type_hint": None,
                        "scrape_timestamp": ts,
                        "growth_val": float(it.get("value", 200))
                    })

    # Category overview files
    for sbc_file in ["source_b_category.json", "raw/source_b/source_b_category_raw.json"]:
        sbc_path = DATA_DIR / sbc_file
        if sbc_path.exists():
            with open(sbc_path, "r", encoding="utf-8") as f:
                sbc_data = json.load(f)
            ts = sbc_data.get("scrape_timestamp_utc", datetime.now(timezone.utc).isoformat())
            
            # Past 7 days rising
            for it in sbc_data.get("related_queries", {}).get("past_7_days", {}).get("rising", []):
                q = it.get("query")
                if q:
                    candidates.append({
                        "keyword": q,
                        "source": "Source B: Category 563 (Pets & Animals)",
                        "metric_type": "rising",
                        "pet_type_hint": it.get("pet_type"),
                        "scrape_timestamp": it.get("scrape_timestamp") or ts,
                        "growth_val": 400.0
                    })
                    
            # Past 3 months rising
            for it in sbc_data.get("related_queries", {}).get("past_3_months", {}).get("rising", []):
                q = it.get("query")
                if q:
                    candidates.append({
                        "keyword": q,
                        "source": "Source B: Category 563 (Pets & Animals)",
                        "metric_type": "rising",
                        "pet_type_hint": it.get("pet_type"),
                        "scrape_timestamp": it.get("scrape_timestamp") or ts,
                        "growth_val": 250.0
                    })

    # ----------------------------------------------------
    # Source C: Explore 10 Seed Keywords
    # ----------------------------------------------------
    source_c_files = glob.glob(str(RAW_DIR / "source_c" / "*.json"))
    for cp in source_c_files:
        with open(cp, "r", encoding="utf-8") as f:
            sc_data = json.load(f)
        ts = sc_data.get("timestamp_utc", datetime.now(timezone.utc).isoformat())
        seed = sc_data.get("query_or_category", "")
        hint = "cat" if "cat" in seed.lower() else ("dog" if any(w in seed.lower() for w in ["dog", "puppy"]) else None)
        rq = sc_data.get("data", {}).get("related_queries", {})
        
        for it in rq.get("rising", []):
            q = it.get("query")
            if q:
                candidates.append({
                    "keyword": q,
                    "source": "Source C: Explore (Seed Keywords)",
                    "metric_type": "rising",
                    "pet_type_hint": hint,
                    "scrape_timestamp": ts,
                    "growth_val": float(it.get("value", 250))
                })
                
        for it in rq.get("top", []):
            q = it.get("query")
            if q:
                candidates.append({
                    "keyword": q,
                    "source": "Source C: Explore (Seed Keywords)",
                    "metric_type": "top",
                    "pet_type_hint": hint,
                    "scrape_timestamp": ts,
                    "growth_val": float(it.get("value", 50))
                })

    # Additional Source C files (source_c_cats.json, source_c_dogs.json)
    sc_cats_path = DATA_DIR / "source_c_cats.json"
    if sc_cats_path.exists():
        with open(sc_cats_path, "r", encoding="utf-8") as f:
            sc_cats = json.load(f)
        ts = sc_cats.get("scrape_timestamp_utc", datetime.now(timezone.utc).isoformat())
        for kw, kw_info in sc_cats.get("keywords", {}).items():
            for v_query in kw_info.get("autocomplete_variations", []):
                candidates.append({
                    "keyword": v_query,
                    "source": "Source C: Explore (Seed Keywords)",
                    "metric_type": "rising",
                    "pet_type_hint": "cat",
                    "scrape_timestamp": ts,
                    "growth_val": 150.0
                })

    sc_dogs_path = DATA_DIR / "source_c_dogs.json"
    if sc_dogs_path.exists():
        with open(sc_dogs_path, "r", encoding="utf-8") as f:
            sc_dogs = json.load(f)
        ts = sc_dogs.get("scrape_timestamp_utc", datetime.now(timezone.utc).isoformat())
        for kw, kw_info in sc_dogs.get("keywords", {}).items():
            for v_query in kw_info.get("autocomplete_variations", []) + kw_info.get("autocomplete_suggestions", []):
                candidates.append({
                    "keyword": v_query,
                    "source": "Source C: Explore (Seed Keywords)",
                    "metric_type": "rising",
                    "pet_type_hint": "dog",
                    "scrape_timestamp": ts,
                    "growth_val": 150.0
                })

    return candidates


# ==============================================================================
# 5. PIPELINE EXECUTION & STANDARDIZATION
# ==============================================================================

def run_filtering_pipeline() -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    Executes ingestion, filtering, deduplication, and schema formatting.
    """
    # Ensure processed directory exists
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    
    # Copy existing site topics to data/processed/existing_site_topics.json if not present
    if SITE_TOPICS_SOURCE.exists() and not PROCESSED_SITE_TOPICS.exists():
        shutil.copyfile(SITE_TOPICS_SOURCE, PROCESSED_SITE_TOPICS)

    blacklist_phrases, _ = load_existing_site_blacklist()
    all_candidates = ingest_all_raw_trends()
    
    stats = {
        "total_ingested": len(all_candidates),
        "excluded_invalid": 0,
        "excluded_site_duplicates": 0,
        "excluded_quality_rules": 0,
        "excluded_non_pet_type": 0,
        "retained_total": 0,
        "retained_cat": 0,
        "retained_dog": 0,
        "retained_seasonal": 0,
        "retained_rising": 0,
        "retained_flat": 0
    }
    
    # Deduplication map: normalized_keyword -> trend_record
    dedup_map: Dict[str, Dict[str, Any]] = {}
    
    for item in all_candidates:
        raw_kw = item.get("keyword")
        if not isinstance(raw_kw, str) or not raw_kw.strip():
            stats["excluded_invalid"] += 1
            continue
            
        kw_norm = " ".join(raw_kw.strip().lower().split())
        
        # Check site duplicates
        is_dup, dup_reason = is_site_duplicate(kw_norm, blacklist_phrases)
        if is_dup:
            stats["excluded_site_duplicates"] += 1
            continue
            
        # Check exclusion rules (non-pet, gossip, medical advice, other animals)
        is_ex, ex_reason = check_exclusions(kw_norm)
        if is_ex:
            stats["excluded_quality_rules"] += 1
            continue
            
        # Classify pet type strictly
        pet_type = classify_pet_type(kw_norm, default_hint=item.get("pet_type_hint"))
        if not pet_type or pet_type not in ("cat", "dog"):
            stats["excluded_non_pet_type"] += 1
            continue
            
        # Classify velocity, seasonality, and search intent
        metric_type = item.get("metric_type", "rising")
        growth_val = item.get("growth_val")
        trend_dir, season_notes, velocity = classify_velocity_and_seasonality(kw_norm, metric_type, growth_val)
        search_intent = classify_search_intent(kw_norm)
        
        if kw_norm not in dedup_map:
            dedup_map[kw_norm] = {
                "keyword": kw_norm,
                "pet_type": pet_type,
                "source": item["source"],
                "metric_type": metric_type,
                "trend_direction": trend_dir,
                "seasonality_notes": season_notes,
                "search_intent": search_intent,
                "scrape_timestamp": item["scrape_timestamp"],
                "velocity": velocity,
                "_seen_sources": {item["source"]}
            }
        else:
            existing = dedup_map[kw_norm]
            existing["_seen_sources"].add(item["source"])
            
            # Prioritize rising metric type
            if metric_type == "rising":
                existing["metric_type"] = "rising"
                if existing["trend_direction"] != "seasonal":
                    existing["trend_direction"] = "rising"
                    existing["velocity"] = velocity
                    
            # Prioritize seasonal classification if detected in any query instance
            if trend_dir == "seasonal":
                existing["trend_direction"] = "seasonal"
                existing["seasonality_notes"] = season_notes

            # Keep latest scrape timestamp
            if item["scrape_timestamp"] > existing["scrape_timestamp"]:
                existing["scrape_timestamp"] = item["scrape_timestamp"]

    # Finalize records matching PROJECT.md contract exactly
    final_records: List[Dict[str, Any]] = []
    for kw_norm, rec in dedup_map.items():
        # Combine multi-source mentions cleanly
        seen = sorted(list(rec["_seen_sources"]))
        source_label = seen[0] if len(seen) == 1 else f"{seen[0]} (+{len(seen)-1} sources)"
        
        standard_record = {
            "keyword": rec["keyword"],
            "pet_type": rec["pet_type"],
            "source": source_label,
            "metric_type": rec["metric_type"],
            "trend_direction": rec["trend_direction"],
            "seasonality_notes": rec["seasonality_notes"],
            "search_intent": rec["search_intent"],
            "scrape_timestamp": rec["scrape_timestamp"]
        }
        final_records.append(standard_record)
        
        # Update statistics
        stats["retained_total"] += 1
        if rec["pet_type"] == "cat":
            stats["retained_cat"] += 1
        else:
            stats["retained_dog"] += 1
            
        if rec["trend_direction"] == "seasonal":
            stats["retained_seasonal"] += 1
        elif rec["trend_direction"] == "rising":
            stats["retained_rising"] += 1
        else:
            stats["retained_flat"] += 1

    # Sort records: seasonal first, then rising, then flat; alphabetically within
    final_records.sort(key=lambda r: (0 if r["trend_direction"] == "seasonal" else (1 if r["trend_direction"] == "rising" else 2), r["keyword"]))

    # Save to disk
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(final_records, f, indent=2, ensure_ascii=False)

    return final_records, stats


def main():
    print("=" * 70)
    print("Google Trends Data Filtering & Deduplication Pipeline (Milestone 3)")
    print("=" * 70)
    
    records, stats = run_filtering_pipeline()
    
    print("\n[+] Ingestion & Quality Filtering Complete:")
    print(f"  - Total Raw Candidates Ingested:   {stats['total_ingested']}")
    print(f"  - Excluded Invalid / Non-string:     {stats['excluded_invalid']}")
    print(f"  - Excluded Site Duplicates:          {stats['excluded_site_duplicates']}")
    print(f"  - Excluded Quality (Non-pet/Gossip): {stats['excluded_quality_rules']}")
    print(f"  - Excluded Other Species / No Pet:   {stats['excluded_non_pet_type']}")
    print("-" * 50)
    print(f"  - TOTAL RETAINED UNIQUE TRENDS:      {stats['retained_total']}")
    print(f"    * Cat Trends:                      {stats['retained_cat']}")
    print(f"    * Dog Trends:                      {stats['retained_dog']}")
    print(f"    * Seasonal Trends:                 {stats['retained_seasonal']}")
    print(f"    * Rising Trends:                   {stats['retained_rising']}")
    print(f"    * Flat Trends:                     {stats['retained_flat']}")
    print("-" * 50)
    print(f"[+] Output successfully saved to: {OUTPUT_FILE}")
    print("=" * 70)


if __name__ == "__main__":
    main()
