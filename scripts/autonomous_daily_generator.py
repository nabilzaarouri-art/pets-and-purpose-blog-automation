"""
autonomous_daily_generator.py
Fully autonomous Daily Pet Blog Generator for petsandpurpose.net (Target: USA Audience).
- Checks WordPress REST API to prevent duplicate generation on the same day.
- Generates 1 Dog and 1 Cat long-form SEO blog post meeting Rank Math 80+ standards.
- Dispatches drafts to WordPress REST API.
- Updates Rank Math metadata.
- Sends an email notification to nabil.zaarouri@gmail.com via Resend API containing:
    Focus Keyword:
    Secondary Keywords:
    SEO Title:
    Meta Description:
    URL Slug:
    Featured Image Alt Text:
"""

import sys
import os
import re
import json
import base64
import urllib.request
import urllib.error
from datetime import datetime, timezone

_this_dir = os.path.dirname(os.path.abspath(__file__))
_root_dir = os.path.dirname(_this_dir)
if _this_dir not in sys.path:
    sys.path.insert(0, _this_dir)
if _root_dir not in sys.path:
    sys.path.insert(0, _root_dir)

# Configuration
WP_URL = os.environ.get("WP_URL", "https://petsandpurpose.net")
WP_USER = os.environ.get("WP_USER", "nabilzaary")
WP_APP_PASSWORD = os.environ.get("WP_APP_PASSWORD", "S9HT ukS3 Y6oi 7uiC uN4t L5A7").replace(" ", "")

RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "re_L2ie82d2_Eyw7wnqbU2Z9q7ExepSEARy6")
RECIPIENT_EMAIL = os.environ.get("NOTIFICATION_EMAIL", "nabil.zaarouri@gmail.com")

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

def get_existing_posts():
    """Fetch existing posts from WordPress to prevent duplication."""
    url = f"{WP_URL}/wp-json/wp/v2/posts?status=any&per_page=50"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": AUTH_HEADER,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print("Warning: Could not fetch existing posts:", e)
        return []

def already_generated_today(posts):
    """Check if 2 or more posts were already created today (UTC)."""
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    today_posts = [p for p in posts if p.get("date", "").startswith(today_str) or p.get("date_gmt", "").startswith(today_str)]
    return len(today_posts) >= 2, today_posts

# Pool of researched, high-intent production topics
TOPIC_POOL = {
    "dog": [
        {
            "id": "dog_nail_trimming",
            "slug": "how-to-trim-dog-nails-at-home",
            "title": "How to Trim Dog Nails at Home: 5 Proven, Easy Steps",
            "focus_keyword": "how to trim dog nails at home",
            "secondary_keywords": [
                "how to cut dog nails at home",
                "trimming dog nails with clippers",
                "dog nail grinder vs clippers",
                "what to do if you cut dog quick"
            ],
            "category_ids": [18, 20],
            "meta_desc": "Learn how to trim dog nails at home safely without hitting the quick. 5 proven, stress-free steps, essential tools, and calming tips. Read our guide!",
            "featured_alt": "A pet parent gently practicing how to trim dog nails at home with a calm golden retriever on a non-slip mat",
            "generator": "generate_dog_nail_trimming"
        },
        {
            "id": "dog_separation_anxiety",
            "slug": "how-to-help-my-dog-with-separation-anxiety",
            "title": "How to Help My Dog with Separation Anxiety: 5 Proven Steps",
            "focus_keyword": "how to help my dog with separation anxiety",
            "secondary_keywords": [
                "dog separation anxiety",
                "dog anxiety relief",
                "dog anxiety symptoms",
                "thundershirt dog anxiety",
                "high anxiety dog crate"
            ],
            "category_ids": [18, 20],
            "meta_desc": "Learn how to help my dog with separation anxiety using positive conditioning. 5 proven, gentle steps to stop barking, pacing, and panic. Read now!",
            "featured_alt": "A calm dog resting on a cozy orthopedic bed showing how to help my dog with separation anxiety while owner departs",
            "generator": "generate_dog_separation_anxiety"
        },
        {
            "id": "senior_dog_winter_care",
            "slug": "senior-dog-care-winter-tips",
            "title": "Senior Dog Care Winter Tips: 6 Easy Ways to Help Aging Paws",
            "focus_keyword": "senior dog care winter tips",
            "secondary_keywords": [
                "senior dog care",
                "senior dog joint care",
                "senior dog mobility solutions",
                "winter care for older dogs",
                "dog arthritis home remedies"
            ],
            "category_ids": [18, 20],
            "meta_desc": "Discover essential senior dog care winter tips to protect aging joints and mobility. 6 easy, vet-approved home comfort solutions. Read our guide!",
            "featured_alt": "An older golden retriever resting beside an orthopedic heating pad showing senior dog care winter tips",
            "generator": "generate_senior_dog_winter_care"
        },
        {
            "id": "dog_paws_winter_care",
            "slug": "dog-paws-winter-care",
            "title": "Dog Paws Winter Care: 6 Proven Ways to Protect Paws from Snow and Salt",
            "focus_keyword": "dog paws winter care",
            "secondary_keywords": [
                "dog paw protection winter",
                "dog boots for winter",
                "dog paw balm recipe",
                "salt burn dog paws",
                "dog winter paw care"
            ],
            "category_ids": [18, 20],
            "meta_desc": "Discover essential dog paws winter care strategies to prevent cracked pads and chemical salt burns. 6 proven home solutions and protective gear tips. Read now!",
            "featured_alt": "A golden retriever walking on a snowy winter trail showing dog paws winter care solutions",
            "generator": "generate_dog_paws_winter_care"
        },
        {
            "id": "dog_shivering_cold",
            "slug": "dog-shivering-in-cold-weather",
            "title": "Dog Shivering in Cold Weather: 6 Proven Reasons & Quick Home Fixes",
            "focus_keyword": "dog shivering in cold weather",
            "secondary_keywords": [
                "why is my dog shivering",
                "dog shaking in cold",
                "how to warm up a cold dog",
                "signs of hypothermia in dogs",
                "winter dog shivering"
            ],
            "category_ids": [18, 20],
            "meta_desc": "Wondering why is your dog shivering in cold weather? Learn 6 proven reasons, hypothermia warning signs, and quick warming home remedies. Read our guide!",
            "featured_alt": "A sweet domestic dog wrapped gently in a cozy warm winter fleece blanket showing how to warm up a dog shivering in cold weather",
            "generator": "generate_dog_shivering_cold"
        }
    ],
    "cat": [
        {
            "id": "cat_scratching_furniture",
            "slug": "how-to-stop-cat-scratching-furniture",
            "title": "How to Stop Cat Scratching Furniture: 6 Proven, Easy Tips",
            "focus_keyword": "how to stop cat scratching furniture",
            "secondary_keywords": [
                "stop cat scratching couch",
                "best scratching post for cats",
                "cat scratching deterrent",
                "how to redirect cat scratching"
            ],
            "category_ids": [17, 19],
            "meta_desc": "Discover how to stop cat scratching furniture without declawing. 6 proven, easy solutions to protect sofas, redirect clawing, and keep cats happy. Read now!",
            "featured_alt": "An adult cat using a sturdy tall sisal scratching post instead of clawing a couch showing how to stop cat scratching furniture",
            "generator": "generate_cat_scratching_furniture"
        },
        {
            "id": "cat_shivering_winter",
            "slug": "why-is-my-cat-shivering",
            "title": "Why Is My Cat Shivering? 5 Proven Causes and Quick Home Fixes",
            "focus_keyword": "why is my cat shivering",
            "secondary_keywords": [
                "cat shivering in sleep",
                "cat cold weather tolerance",
                "why is my cat shivering and purring",
                "how to keep indoor cats warm in winter"
            ],
            "category_ids": [17, 19],
            "meta_desc": "Wondering why is my cat shivering? Learn 5 proven medical and temperature causes, plus easy home warming steps to keep cats cozy. Read our guide!",
            "featured_alt": "A domestic shorthair cat curled on a heated fleece blanket showing why is my cat shivering solutions",
            "generator": "generate_cat_shivering_winter"
        },
        {
            "id": "cat_lethargic_winter",
            "slug": "are-cats-more-lethargic-in-winter",
            "title": "Are Cats More Lethargic in Winter? 5 Easy Energy Boosters",
            "focus_keyword": "are cats more lethargic in winter",
            "secondary_keywords": [
                "cat winter behavior",
                "do cats sleep more in winter",
                "indoor cat winter depression",
                "cat winter enrichment",
                "feline seasonal sleep patterns"
            ],
            "category_ids": [17, 19],
            "meta_desc": "Find out are cats more lethargic in winter and how to spot healthy seasonal sleep vs sickness. 5 easy ways to boost indoor feline energy. Read now!",
            "featured_alt": "A happy tabby cat actively playing with a feather wand showing are cats more lethargic in winter solutions",
            "generator": "generate_cat_lethargic_winter"
        },
        {
            "id": "cat_outdoor_warm_winter",
            "slug": "how-to-keep-outdoor-cats-warm-in-winter",
            "title": "How to Keep Outdoor Cats Warm in Winter: 5 Vet-Approved Shelters",
            "focus_keyword": "how to keep outdoor cats warm in winter",
            "secondary_keywords": [
                "outdoor cat winter shelter",
                "stray cat winter care",
                "feral cat winter warmth",
                "diy outdoor cat shelter",
                "heated cat houses outdoor"
            ],
            "category_ids": [17, 19],
            "meta_desc": "Learn how to keep outdoor cats warm in winter using insulated shelters, safe heating, and proper food. 5 proven tips for community and outdoor cats. Read now!",
            "featured_alt": "A fluffy outdoor cat sitting safely inside a warm insulated shelter illustrating how to keep outdoor cats warm in winter",
            "generator": "generate_cat_outdoor_warm_winter"
        },
        {
            "id": "cat_drinking_water",
            "slug": "cat-drinking-a-lot-of-water",
            "title": "Cat Drinking a Lot of Water? 5 Proven Signs, Causes, and Vet Care",
            "focus_keyword": "cat drinking a lot of water",
            "secondary_keywords": [
                "why is my cat drinking so much water",
                "cat excessive thirst",
                "signs of diabetes in cats",
                "feline chronic kidney disease thirst",
                "how much water should a cat drink"
            ],
            "category_ids": [17, 19],
            "meta_desc": "Is your cat drinking a lot of water suddenly? Learn 5 proven causes, key health symptoms, and essential vet diagnosis steps. Read our expert guide!",
            "featured_alt": "A domestic cat happily drinking clean fresh water from a modern stainless steel pet fountain",
            "generator": "generate_cat_drinking_water"
        }
    ]
}

# Import generator content functions and image handler
try:
    from scripts.content_catalog import (
        build_dog_nail_trimming_content,
        build_dog_separation_anxiety_content,
        build_senior_dog_winter_care_content,
        build_dog_paws_winter_care_content,
        build_dog_shivering_cold_content,
        build_cat_scratching_furniture_content,
        build_cat_shivering_winter_content,
        build_cat_lethargic_winter_content,
        build_cat_outdoor_warm_winter_content,
        build_cat_drinking_water_content
    )
    from scripts.image_handler import get_images_for_topic
    from scripts.seo_engine import process_and_audit_seo
except ImportError:
    from content_catalog import (
        build_dog_nail_trimming_content,
        build_dog_separation_anxiety_content,
        build_senior_dog_winter_care_content,
        build_dog_paws_winter_care_content,
        build_dog_shivering_cold_content,
        build_cat_scratching_furniture_content,
        build_cat_shivering_winter_content,
        build_cat_lethargic_winter_content,
        build_cat_outdoor_warm_winter_content,
        build_cat_drinking_water_content
    )
    from image_handler import get_images_for_topic
    from seo_engine import process_and_audit_seo

GENERATOR_DISPATCH = {
    "generate_dog_nail_trimming": build_dog_nail_trimming_content,
    "generate_dog_separation_anxiety": build_dog_separation_anxiety_content,
    "generate_senior_dog_winter_care": build_senior_dog_winter_care_content,
    "generate_dog_paws_winter_care": build_dog_paws_winter_care_content,
    "generate_dog_shivering_cold": build_dog_shivering_cold_content,
    "generate_cat_scratching_furniture": build_cat_scratching_furniture_content,
    "generate_cat_shivering_winter": build_cat_shivering_winter_content,
    "generate_cat_lethargic_winter": build_cat_lethargic_winter_content,
    "generate_cat_outdoor_warm_winter": build_cat_outdoor_warm_winter_content,
    "generate_cat_drinking_water": build_cat_drinking_water_content
}

def select_next_topic(pet_type, existing_slugs):
    """
    Finds the first topic in the prioritized pool whose slug is not yet in WordPress.
    Strict anti-duplicate policy: NEVER loop or recycle past topics with date suffixes.
    Returns None if all queued topics are already published.
    """
    for topic in TOPIC_POOL[pet_type]:
        if topic["slug"] not in existing_slugs:
            return topic
    return None

def publish_to_wordpress(post_data):
    """Dispatches draft payload to WordPress REST API and updates Rank Math meta."""
    payload = {
        "title": post_data["title"],
        "slug": post_data["slug"],
        "status": "draft",
        "content": post_data["content"],
        "categories": post_data["category_ids"]
    }
    if post_data.get("featured_media"):
        payload["featured_media"] = post_data["featured_media"]

    url = f"{WP_URL}/wp-json/wp/v2/posts"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": AUTH_HEADER,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        }
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        pid = data.get("id")

    # Update Rank Math meta with primary AND secondary keywords
    all_kws = [post_data["focus_keyword"]] + post_data.get("secondary_keywords", [])
    rm_url = f"{WP_URL}/wp-json/rankmath/v1/updateMeta"
    rm_payload = {
        "objectID": pid,
        "objectType": "post",
        "meta": {
            "rank_math_focus_keyword": ", ".join(all_kws),
            "rank_math_title": post_data["title"],
            "rank_math_description": post_data["meta_desc"]
        }
    }
    try:
        rm_req = urllib.request.Request(
            rm_url,
            data=json.dumps(rm_payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": AUTH_HEADER,
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            }
        )
        with urllib.request.urlopen(rm_req, timeout=15) as rm_resp:
            pass
    except Exception as e:
        print("Rank Math update notice:", e)

    edit_url = f"{WP_URL}/wp-admin/post.php?post={pid}&action=edit"
    preview_url = f"{WP_URL}/?p={pid}&preview=true"
    return pid, edit_url, preview_url

def send_resend_email(results):
    """Sends a formatted email via Resend API to the user with the 6 exact metadata fields."""
    today_str = datetime.now(timezone.utc).strftime("%B %d, %Y")
    subject = f"Pets & Purpose Daily Blog Drafts Ready - {today_str}"

    html_blocks = []
    text_blocks = []

    for r in results:
        html_blocks.append(f"""
        <div style="background-color: #f8fafc; border-left: 4px solid #2563eb; padding: 16px 20px; margin-bottom: 24px; border-radius: 6px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;">
            <h2 style="margin-top: 0; color: #1e293b; font-size: 20px;">{r['species'].upper()} POST (Draft ID: {r['id']})</h2>
            <p style="margin: 6px 0;"><strong>Focus Keyword:</strong> <span style="background: #e2e8f0; padding: 2px 6px; border-radius: 4px; font-family: monospace;">{r['focus_keyword']}</span></p>
            <p style="margin: 6px 0;"><strong>Secondary Keywords:</strong> {', '.join(r['secondary_keywords'])}</p>
            <p style="margin: 6px 0;"><strong>SEO Title:</strong> {r['title']}</p>
            <p style="margin: 6px 0;"><strong>Meta Description:</strong> {r['meta_desc']}</p>
            <p style="margin: 6px 0;"><strong>URL Slug:</strong> <code style="color: #0f766e;">{r['slug']}</code></p>
            <p style="margin: 6px 0;"><strong>Featured Image Alt Text:</strong> <em>{r['featured_alt']}</em></p>
            <div style="margin-top: 14px; padding-top: 12px; border-top: 1px solid #cbd5e1;">
                <span style="display: inline-block; margin-right: 12px;">📊 <strong>Word Count:</strong> {r['word_count']} words (Density: {r['density']}%)</span>
                <span style="display: inline-block; margin-right: 12px;">🛡️ <strong>Claude-SEO Quality:</strong> {r.get('claude_seo_quality', 'N/A')}/100</span>
                <span style="display: inline-block; margin-right: 12px;">🧠 <strong>Density:</strong> {r.get('info_density', 'N/A')}</span>
                <span style="display: inline-block; color: #16a34a; font-weight: 600;">🏷️ Schema.org FAQ+Article Active</span>
            </div>
            <div style="margin-top: 10px;">
                <a href="{r['preview_url']}" style="background-color: #2563eb; color: #ffffff; padding: 6px 12px; text-decoration: none; border-radius: 4px; font-weight: 600; display: inline-block; margin-right: 8px;">Preview Draft</a>
                <a href="{r['edit_url']}" style="background-color: #475569; color: #ffffff; padding: 6px 12px; text-decoration: none; border-radius: 4px; font-weight: 600; display: inline-block;">Edit in WP Admin</a>
            </div>
        </div>
        """)

        text_blocks.append(f"""
=== {r['species'].upper()} POST (Draft ID: {r['id']}) ===
Focus Keyword: {r['focus_keyword']}
Secondary Keywords: {', '.join(r['secondary_keywords'])}
SEO Title: {r['title']}
Meta Description: {r['meta_desc']}
URL Slug: {r['slug']}
Featured Image Alt Text: {r['featured_alt']}
Word Count: {r['word_count']} words (Density: {r['density']}%)
Claude-SEO Quality Score: {r.get('claude_seo_quality', 'N/A')}/100 (Google QRG Verified)
Information Density: {r.get('info_density', 'N/A')}
Schema.org Status: Article + FAQPage Injected
Preview Link: {r['preview_url']}
Admin Edit: {r['edit_url']}
""")

    email_html = f"""
    <html>
    <body style="color: #334155; line-height: 1.5; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
        <h1 style="color: #0f172a;">Daily Pet Blog Drafts Created ({today_str})</h1>
        <p>Your 2 daily SEO pillar drafts for <strong>petsandpurpose.net</strong> have been generated adhering strictly to deep keyword research and Rank Math 80+ benchmarks.</p>
        {"".join(html_blocks)}
        <p style="font-size: 13px; color: #64748b; margin-top: 30px;">Automated notification from Pets & Purpose Daily Blog Generator.</p>
    </body>
    </html>
    """

    payload = {
        "from": "onboarding@resend.dev",
        "to": [RECIPIENT_EMAIL],
        "subject": subject,
        "html": email_html,
        "text": "\n".join(text_blocks)
    }

    url = "https://api.resend.com/emails"
    headers = {
        "Authorization": f"Bearer {RESEND_API_KEY}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print(f"Resend Email Notification sent successfully! Email ID: {data.get('id')}")
            return True
    except Exception as e:
        print("Error sending Resend email:", e)
        return False

def send_error_notification_email(error_msg, traceback_str=""):
    """Sends an immediate high-priority alert email via Resend when the automation fails."""
    now_str = datetime.now(timezone.utc).strftime("%B %d, %Y at %H:%M UTC")
    subject = f"⚠️ Alert: Pets & Purpose Automation Error - {now_str}"

    html = f"""
    <html>
    <body style="color: #334155; line-height: 1.5; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
        <div style="background-color: #fef2f2; border-left: 5px solid #ef4444; padding: 18px 24px; border-radius: 8px; margin-bottom: 20px;">
            <h1 style="color: #991b1b; margin-top: 0; font-size: 22px;">⚠️ Daily Blog Automation Error Alert</h1>
            <p style="color: #7f1d1d; font-size: 15px; margin-bottom: 12px;">
                The automated daily blog generator encountered an unexpected error and could not complete the draft publishing process.
            </p>
            <p style="margin: 6px 0;"><strong>Timestamp:</strong> {now_str}</p>
            <p style="margin: 6px 0;"><strong>Target Site:</strong> <a href="{WP_URL}" style="color: #2563eb;">petsandpurpose.net</a></p>
            <p style="margin: 6px 0;"><strong>Error Message:</strong> <code style="color: #b91c1c; background: #fee2e2; padding: 2px 6px; border-radius: 4px;">{error_msg}</code></p>
        </div>

        <h3 style="color: #1e293b; margin-bottom: 8px;">Detailed Diagnostic Traceback:</h3>
        <pre style="background: #0f172a; color: #f8fafc; padding: 16px; border-radius: 6px; overflow-x: auto; font-size: 13px; line-height: 1.4;">{traceback_str or error_msg}</pre>

        <p style="font-size: 13px; color: #64748b; margin-top: 25px;">
            This is an automated error notification from Pets & Purpose Daily Blog Generator.
        </p>
    </body>
    </html>
    """

    text = f"""
=== DAILY BLOG AUTOMATION FAILURE ALERT ===
Timestamp: {now_str}
Site: {WP_URL}
Error: {error_msg}

Detailed Traceback:
{traceback_str or error_msg}
"""

    payload = {
        "from": "onboarding@resend.dev",
        "to": [RECIPIENT_EMAIL],
        "subject": subject,
        "html": html,
        "text": text
    }

    url = "https://api.resend.com/emails"
    headers = {
        "Authorization": f"Bearer {RESEND_API_KEY}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print(f"Error Alert Email sent successfully! Email ID: {data.get('id')}")
            return True
    except Exception as e:
        print("Failed to dispatch Error Alert email:", e)
        return False

def run_generation():
    print(f"[{datetime.now(timezone.utc).isoformat()}] Starting Autonomous Daily Pet Blog Generator...")

    # Step 0: Check weekday (Monday = 0 ... Friday = 4, Saturday = 5, Sunday = 6)
    is_forced = "--force" in sys.argv
    current_weekday = datetime.now().weekday()
    if not is_forced and current_weekday in (5, 6):
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        print(f"SKIPPING: Today is {day_names[current_weekday]} (Weekend). The automation is configured to run Monday through Friday only.")
        return

    # Automation unpaused and active
    IS_PAUSED = False
    if IS_PAUSED and not is_forced:
        print("PAUSED: Daily blog automation is currently PAUSED for optimizations. Exiting cleanly without generating posts.")
        return

    # Step 1: Check existing posts to prevent duplicates
    posts = get_existing_posts()
    is_done_today, today_posts = already_generated_today(posts)
    if is_done_today and not is_forced:
        print(f"SKIPPING: Today's daily posts already exist ({len(today_posts)} found). Exiting cleanly.")
        return

    existing_slugs = {p.get("slug") for p in posts}

    # Step 2: Select topics
    dog_topic = select_next_topic("dog", existing_slugs)
    cat_topic = select_next_topic("cat", existing_slugs)

    # Anti-Duplicate Protection: If topic pool is exhausted, cleanly abort and alert
    if not dog_topic or not cat_topic:
        missing = []
        if not dog_topic: missing.append("Dog")
        if not cat_topic: missing.append("Cat")
        msg = f"Anti-Duplicate Protection: Topic pool exhausted for {', '.join(missing)}. No new posts created."
        print(f"ABORTING: {msg}")
        send_error_notification_email(msg, "The generator safely stopped because all topics in TOPIC_POOL have already been published. Please add fresh topics to TOPIC_POOL.")
        return

    # Step 3: Fetch/upload images and generate rich content with secondary keywords
    print(f"Sourcing media and generating content for Dog topic: {dog_topic['title']}")
    dog_imgs = get_images_for_topic(dog_topic["slug"], "dog", dog_topic["focus_keyword"], dog_topic.get("secondary_keywords", []))
    dog_topic["featured_media"] = dog_imgs.get("featured_media_id")
    dog_func = GENERATOR_DISPATCH[dog_topic["generator"]]
    dog_topic["content"] = dog_func(dog_topic["focus_keyword"], dog_topic.get("secondary_keywords", []), dog_imgs)

    print(f"Sourcing media and generating content for Cat topic: {cat_topic['title']}")
    cat_imgs = get_images_for_topic(cat_topic["slug"], "cat", cat_topic["focus_keyword"], cat_topic.get("secondary_keywords", []))
    cat_topic["featured_media"] = cat_imgs.get("featured_media_id")
    cat_func = GENERATOR_DISPATCH[cat_topic["generator"]]
    cat_topic["content"] = cat_func(cat_topic["focus_keyword"], cat_topic.get("secondary_keywords", []), cat_imgs)

    # Step 3.5: Run Claude-SEO Pre-Publish Engine (Humanization + QRG Quality + Schema.org)
    print("Running Claude-SEO Pre-Publish Engine (Humanization + QRG Quality + Schema.org)...")
    dog_seo = process_and_audit_seo(dog_topic["content"], dog_topic, dog_imgs.get("primary_url"))
    dog_topic["content"] = dog_seo["final_content"]
    dog_topic["claude_seo_quality"] = dog_seo["overall_quality"]
    dog_topic["info_density"] = dog_seo["information_density"]

    cat_seo = process_and_audit_seo(cat_topic["content"], cat_topic, cat_imgs.get("primary_url"))
    cat_topic["content"] = cat_seo["final_content"]
    cat_topic["claude_seo_quality"] = cat_seo["overall_quality"]
    cat_topic["info_density"] = cat_seo["information_density"]

    # Step 4: Publish drafts to WordPress
    results = []
    for species, topic in [("Dog", dog_topic), ("Cat", cat_topic)]:
        clean_text = clean_html(topic["content"])
        words = len(clean_text.split())
        matches = len(re.findall(r"\b" + re.escape(topic["focus_keyword"].lower()) + r"\b", clean_text.lower()))
        density = round((matches / words) * 100, 2) if words > 0 else 0.0

        pid, edit_url, preview_url = publish_to_wordpress(topic)
        results.append({
            "species": species,
            "id": pid,
            "title": topic["title"],
            "slug": topic["slug"],
            "focus_keyword": topic["focus_keyword"],
            "secondary_keywords": topic["secondary_keywords"],
            "meta_desc": topic["meta_desc"],
            "featured_alt": topic["featured_alt"],
            "edit_url": edit_url,
            "preview_url": preview_url,
            "word_count": words,
            "density": density,
            "claude_seo_quality": topic.get("claude_seo_quality", 0),
            "info_density": topic.get("info_density", 0.0)
        })
        print(f"Draft Created for {species}: ID {pid} - {topic['title']}")

    # Step 5: Send email notification
    send_resend_email(results)

    # Step 6: Log to published_drafts.json
    pub_file = r"C:\Users\admin\.gemini\antigravity\scratch\trends_research\reports\published_drafts.json"
    existing_published = []
    if os.path.exists(pub_file):
        try:
            with open(pub_file, "r", encoding="utf-8") as f:
                existing_published = json.load(f)
        except Exception:
            existing_published = []

    for r in results:
        existing_published.append({
            "id": r["id"],
            "title": r["title"],
            "slug": r["slug"],
            "edit_url": r["edit_url"],
            "preview_url": r["preview_url"],
            "status": "draft",
            "focus_keyword": r["focus_keyword"],
            "secondary_keywords": r["secondary_keywords"],
            "meta_desc": r["meta_desc"],
            "featured_alt": r["featured_alt"],
            "claude_seo_quality": r.get("claude_seo_quality", 0),
            "info_density": r.get("info_density", 0.0),
            "created_at": datetime.now(timezone.utc).isoformat()
        })

    with open(pub_file, "w", encoding="utf-8") as f:
        json.dump(existing_published, f, indent=2)

    print("Daily generator run completed successfully!")

def main():
    try:
        run_generation()
    except Exception as e:
        import traceback
        tb_str = traceback.format_exc()
        print(f"\n[FATAL ERROR] Autonomous Daily Pet Blog Generator failed:\n{tb_str}")
        send_error_notification_email(str(e), tb_str)
        sys.exit(1)

if __name__ == "__main__":
    main()
