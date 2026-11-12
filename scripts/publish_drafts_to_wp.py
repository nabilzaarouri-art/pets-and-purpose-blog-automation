"""
WordPress REST API Draft Publisher for petsandpurpose.net
Publishes all 5 researched and verified SEO blog posts as 'draft' status.
"""

import os
import re
import sys
import json
import base64
import urllib.request
import urllib.error

WP_URL = os.environ.get("WP_URL", "https://petsandpurpose.net")
WP_USER = os.environ.get("WP_USER", "")
WP_APP_PASSWORD = os.environ.get("WP_APP_PASSWORD", "")

DRAFTS_DIR = r"C:\Users\admin\.gemini\antigravity\scratch\trends_research\drafts"

DRAFT_FILES = [
    {
        "file": "post_0_pumpkin_dog_treats.md",
        "title": "Homemade Dog Treats with Pumpkin: 4 Easy, Loving Steps",
        "slug": "homemade-dog-treats-with-pumpkin",
        "category_ids": [18, 21],  # Dog Blog, Pet Nutrition
        "focus_keyword": "homemade dog treats with pumpkin",
        "meta_desc": "Bake easy homemade dog treats with pumpkin, peanut butter, and oats. Perfect for sensitive stomachs and 100% holiday-safe. Get the recipe now!"
    },
    {
        "file": "post_1_cat_litter_box.md",
        "title": "Why Does My Cat Keep Pooping Outside the Litter Box? 5 Loving Fixes",
        "slug": "why-does-my-cat-keep-pooping-outside-the-litter-box",
        "category_ids": [17, 19],  # Cat Blog, Cat Guides
        "focus_keyword": "why does my cat keep pooping outside the litter box",
        "meta_desc": "Discover why does my cat keep pooping outside the litter box. Learn 5 easy, vet-approved fixes for cold floors, box aversion, and odor. Read now!"
    },
    {
        "file": "post_2_cat_enrichment.md",
        "title": "Cat Enrichment Ideas DIY: 7 Easy, Loving Winter Projects",
        "slug": "cat-enrichment-ideas-diy",
        "category_ids": [17, 19],  # Cat Blog, Cat Guides
        "focus_keyword": "cat enrichment ideas diy",
        "meta_desc": "Discover simple cat enrichment ideas diy to stop winter boredom. 7 budget-friendly sensory puzzles, scratch boxes, and foraging games. Build now!"
    },
    {
        "file": "post_3_dog_reactive.md",
        "title": "How to Calm a Reactive Dog: 5 Proven, Loving Training Steps",
        "slug": "how-to-calm-a-reactive-dog",
        "category_ids": [18, 20],  # Dog Blog, Dog Guides
        "focus_keyword": "how to calm a reactive dog",
        "meta_desc": "Learn how to calm a reactive dog on leash with proven positive training steps. Stop lunging and barking during walks without punishment. Read now!"
    },
    {
        "file": "post_4_puppy_training.md",
        "title": "When Can You Start Training a Puppy? 4 Easy, Proven Stages",
        "slug": "when-can-you-start-training-a-puppy",
        "category_ids": [18, 20],  # Dog Blog, Dog Guides
        "focus_keyword": "when can you start training a puppy",
        "meta_desc": "Wondering when can you start training a puppy? Learn the exact week-by-week schedule from 8 to 16 weeks for potty, crate, and manners. Read now!"
    }
]

def publish_draft(item, user, app_password):
    file_path = os.path.join(DRAFTS_DIR, item["file"])
    with open(file_path, "r", encoding="utf-8") as f:
        content_raw = f.read()

    # Extract HTML block content starting from first <!-- wp:
    wp_pos = content_raw.find("<!-- wp:")
    if wp_pos != -1:
        post_content = content_raw[wp_pos:].strip()
    else:
        post_content = content_raw

    payload = {
        "title": item["title"],
        "slug": item["slug"],
        "status": "draft",  # STRICT SAFETY: ALWAYS DRAFT
        "content": post_content,
        "categories": item["category_ids"],
        "meta": {
            "rank_math_focus_keyword": item["focus_keyword"],
            "rank_math_description": item["meta_desc"],
            "rank_math_title": item["title"]
        }
    }

    url = f"{WP_URL.rstrip('/')}/wp-json/wp/v2/posts"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    
    # Basic auth
    clean_pwd = app_password.replace(" ", "")
    auth_str = f"{user}:{clean_pwd}"
    auth_b64 = base64.b64encode(auth_str.encode("utf-8")).decode("utf-8")
    req.add_header("Authorization", f"Basic {auth_b64}")

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            post_id = data.get("id")
            edit_url = f"{WP_URL.rstrip('/')}/wp-admin/post.php?post={post_id}&action=edit"
            print(f"[SUCCESS] Draft Created: '{item['title']}' (ID: {post_id})")
            print(f"          Edit URL: {edit_url}")
            return {
                "id": post_id,
                "title": item["title"],
                "slug": item["slug"],
                "edit_url": edit_url,
                "status": data.get("status"),
                "focus_keyword": item["focus_keyword"],
                "categories": item["category_ids"]
            }
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8")
        print(f"[ERROR] HTTP {e.code} for '{item['title']}': {err_msg}")
        # If meta rejected, try without meta:
        if "meta" in err_msg.lower():
            print("         Retrying without custom meta field in top-level payload...")
            del payload["meta"]
            req_retry = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            req_retry.add_header("Authorization", f"Basic {auth_b64}")
            with urllib.request.urlopen(req_retry, timeout=30) as resp2:
                data2 = json.loads(resp2.read().decode("utf-8"))
                post_id = data2.get("id")
                edit_url = f"{WP_URL.rstrip('/')}/wp-admin/post.php?post={post_id}&action=edit"
                print(f"[SUCCESS-RETRY] Draft Created: '{item['title']}' (ID: {post_id})")
                print(f"                Edit URL: {edit_url}")
                return {
                    "id": post_id,
                    "title": item["title"],
                    "slug": item["slug"],
                    "edit_url": edit_url,
                    "status": data2.get("status"),
                    "focus_keyword": item["focus_keyword"],
                    "categories": item["category_ids"]
                }
        return None
    except Exception as e:
        print(f"[ERROR] Unexpected error for '{item['title']}': {e}")
        return None

def main():
    user = WP_USER
    app_pwd = WP_APP_PASSWORD

    if not user or not app_pwd:
        if len(sys.argv) >= 3:
            user = sys.argv[1]
            app_pwd = sys.argv[2]
        else:
            print("Credentials required.")
            sys.exit(1)

    print(f"Publishing {len(DRAFT_FILES)} posts as DRAFTS to {WP_URL}...\n")
    results = []
    for item in DRAFT_FILES:
        res = publish_draft(item, user, app_pwd)
        if res:
            results.append(res)

    results_file = os.path.join(r"C:\Users\admin\.gemini\antigravity\scratch\trends_research\reports", "published_drafts.json")
    with open(results_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print("\n=======================================================")
    print(f"Successfully processed {len(results)} of {len(DRAFT_FILES)} drafts.")
    print(f"Summary written to: {results_file}")
    print("=======================================================")

if __name__ == "__main__":
    main()
