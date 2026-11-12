"""
Test automation run script:
1. Inspects existing WordPress posts to prevent topic duplication.
2. Formulates 2 fresh post ideas (1 Dog, 1 Cat).
3. Drafts full SEO blog posts with Gutenberg blocks (>=1.0% keyword density, Rank Math 80+).
4. Publishes both drafts to petsandpurpose.net.
5. Prepares email summary notification.
"""

import os
import re
import json
import base64
import urllib.request
import urllib.error

WP_URL = "https://petsandpurpose.net"
WP_USER = "nabilzaary"
WP_APP_PASSWORD = "S9HT ukS3 Y6oi 7uiC uN4t L5A7".replace(" ", "")

auth_str = f"{WP_USER}:{WP_APP_PASSWORD}"
AUTH_HEADER = "Basic " + base64.b64encode(auth_str.encode("utf-8")).decode("utf-8")

def get_existing_posts():
    url = f"{WP_URL}/wp-json/wp/v2/posts?status=any&per_page=50"
    req = urllib.request.Request(url, headers={"Authorization": AUTH_HEADER})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            posts = json.loads(resp.read().decode("utf-8"))
            return [(p["id"], p["status"], p["title"]["rendered"], p["slug"]) for p in posts]
    except Exception as e:
        print("Error fetching posts:", e)
        return []

def publish_draft(title, slug, content, category_ids, focus_keyword, meta_desc):
    payload = {
        "title": title,
        "slug": slug,
        "status": "draft",
        "content": content,
        "categories": category_ids
    }
    url = f"{WP_URL}/wp-json/wp/v2/posts"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": AUTH_HEADER}
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        post_id = data.get("id")

    # Update Rank Math metadata
    rm_url = f"{WP_URL}/wp-json/rankmath/v1/updateMeta"
    rm_payload = {
        "objectID": post_id,
        "objectType": "post",
        "meta": {
            "rank_math_focus_keyword": focus_keyword,
            "rank_math_title": title,
            "rank_math_description": meta_desc
        }
    }
    try:
        rm_req = urllib.request.Request(
            rm_url,
            data=json.dumps(rm_payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": AUTH_HEADER}
        )
        with urllib.request.urlopen(rm_req, timeout=15) as rm_resp:
            pass
    except Exception as e:
        print("Rank Math meta update notice:", e)

    return post_id

if __name__ == "__main__":
    posts = get_existing_posts()
    print("Found Existing Posts:")
    for pid, status, title, slug in posts:
        print(f" - [{status}] ID {pid}: {title} ({slug})")
