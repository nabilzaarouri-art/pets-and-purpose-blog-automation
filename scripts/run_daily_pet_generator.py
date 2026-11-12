"""
run_daily_pet_generator.py
Executes the Daily Pet Blog Generator for petsandpurpose.net targeting US Audience.
Produces 2 long-form, publication-ready SEO blog posts (1 Dog, 1 Cat).
Adheres strictly to Rank Math 80+ standards and seo-blog-writer QA rules.
"""

import os
import re
import json
import base64
import urllib.request
import urllib.error
from datetime import datetime, timezone

WP_URL = "https://petsandpurpose.net"
WP_USER = "nabilzaary"
WP_APP_PASSWORD = "S9HT ukS3 Y6oi 7uiC uN4t L5A7".replace(" ", "")

auth_str = f"{WP_USER}:{WP_APP_PASSWORD}"
AUTH_HEADER = "Basic " + base64.b64encode(auth_str.encode("utf-8")).decode("utf-8")

BANNED_WORDS = [
    "delve", "delving", "tapestry", "testament", "beacon",
    "game-changer", "game changer", "revolutionize", "disrupt",
    "in this fast-paced world", "in today's digital age",
    "moreover", "furthermore", "in conclusion", "in summary",
    "it is crucial to remember", "it is essential to note",
    "navigating the landscape", "embark on a journey", "plethora", "myriad"
]

def clean_html(text):
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = re.sub(r"<!--.*?-->", " ", clean)
    return " ".join(clean.split())

def validate_post(post_data):
    clean_text = clean_html(post_data["content"])
    words = clean_text.split()
    total_words = len(words)
    kw = post_data["focus_keyword"].lower()
    kw_words = len(kw.split())

    matches = len(re.findall(r"\b" + re.escape(kw) + r"\b", clean_text.lower()))
    # Rank Math density formula: count / total_words * 100
    density = (matches / total_words) * 100 if total_words > 0 else 0

    first_100 = " ".join(words[:100]).lower()
    last_150 = " ".join(words[-150:]).lower()

    h2_matches = re.findall(r"<h2[^>]*>(.*?)</h2>", post_data["content"], re.IGNORECASE)
    h3_matches = re.findall(r"<h3[^>]*>(.*?)</h3>", post_data["content"], re.IGNORECASE)

    kw_in_h2 = any(kw in h.lower() for h in h2_matches)
    kw_in_h3 = any(kw in h.lower() for h in h3_matches)

    found_banned = []
    lower_text = clean_text.lower()
    for b in BANNED_WORDS:
        if re.search(r"\b" + re.escape(b) + r"\b", lower_text):
            found_banned.append(b)

    # Check links
    ext_links = re.findall(r'href="(https?://[^"]+)"', post_data["content"])
    int_links = [l for l in ext_links if "petsandpurpose.net" in l]
    auth_links = [l for l in ext_links if any(d in l for d in ["avma.org", "akc.org", "vet.cornell.edu", "aspca.org", "humanesociety.org"])]

    # Check image alt
    alts = re.findall(r'alt="([^"]+)"', post_data["content"])
    kw_in_alt = any(kw in a.lower() for a in alts)

    res = {
        "title": post_data["title"],
        "total_words": total_words,
        "keyword_matches": matches,
        "keyword_density": round(density, 2),
        "kw_in_meta_title": kw in post_data["title"].lower(),
        "kw_in_meta_desc": kw in post_data["meta_desc"].lower(),
        "kw_in_slug": kw.replace(" ", "-") in post_data["slug"],
        "kw_in_first_100": kw in first_100,
        "kw_in_last_150": kw in last_150,
        "kw_in_h2": kw_in_h2,
        "kw_in_h3": kw_in_h3,
        "kw_in_alt": kw_in_alt,
        "h2_count": len(h2_matches),
        "h3_count": len(h3_matches),
        "internal_links_count": len(int_links),
        "external_authority_links_count": len(auth_links),
        "banned_words_found": found_banned,
        "meta_title_len": len(post_data["title"]),
        "meta_desc_len": len(post_data["meta_desc"]),
        "passed": (
            total_words >= 1500
            and 1.0 <= density <= 1.8
            and kw in post_data["title"].lower()
            and kw in post_data["meta_desc"].lower()
            and kw.replace(" ", "-") in post_data["slug"]
            and kw in first_100
            and kw_in_h2
            and kw_in_h3
            and kw_in_alt
            and len(int_links) >= 2
            and len(auth_links) >= 2
            and len(found_banned) == 0
            and 45 <= len(post_data["title"]) <= 65
            and 135 <= len(post_data["meta_desc"]) <= 165
        )
    }
    return res
