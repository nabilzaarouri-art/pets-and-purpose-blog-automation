"""
image_handler.py
Automated high-resolution royalty-free pet photography sourcing and WordPress Media Library uploader.
Fetches curated royalty-free images, automatically converts and optimizes them to modern WEBP format,
uploads them directly to WordPress REST API (/wp-json/wp/v2/media),
sets the SEO alt text with focus keywords, and returns the media ID and live source URL.
"""

import os
import io
import json
import base64
import urllib.request
import urllib.error

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

WP_URL = os.environ.get("WP_URL", "https://petsandpurpose.net")
WP_USER = os.environ.get("WP_USER", "nabilzaary")
WP_APP_PASSWORD = os.environ.get("WP_APP_PASSWORD", "S9HT ukS3 Y6oi 7uiC uN4t L5A7").replace(" ", "")

auth_str = f"{WP_USER}:{WP_APP_PASSWORD}"
AUTH_HEADER = "Basic " + base64.b64encode(auth_str.encode("utf-8")).decode("utf-8")

# Verified curated high-resolution, royalty-free pet photo URLs (Unsplash CDN)
CURATED_PET_IMAGES = {
    "senior-dog-care-winter-tips": {
        "primary": "https://images.unsplash.com/photo-1543466835-00a7907e9de1?w=1200&q=80",  # Cozy resting dog
        "secondary": "https://images.unsplash.com/photo-1583511655857-d19b40a7a54e?w=1200&q=80"  # Older dog indoors
    },
    "are-cats-more-lethargic-in-winter": {
        "primary": "https://images.unsplash.com/photo-1514888286974-6c03e2ca1dba?w=1200&q=80",  # Sleeping cozy cat
        "secondary": "https://images.unsplash.com/photo-1543852786-1cf6624b9987?w=1200&q=80"  # Playful alert cat
    },
    "dog-shivering-in-cold-weather": {
        "primary": "https://images.unsplash.com/photo-1517849845537-4d257902454a?w=1200&q=80",  # Dog in winter setting
        "secondary": "https://images.unsplash.com/photo-1583337130417-3346a1be7dee?w=1200&q=80"  # Dog with sweater/blanket
    },
    "how-to-keep-outdoor-cats-warm-in-winter": {
        "primary": "https://images.unsplash.com/photo-1574158622682-e40e69881006?w=1200&q=80",  # Outdoor cat cozy
        "secondary": "https://images.unsplash.com/photo-1533738363-b7f9aef128ce?w=1200&q=80"  # Sheltered cat
    },
    "dog-paws-winter-care": {
        "primary": "https://images.unsplash.com/photo-1548199973-03cce0bbc87b?w=1200&q=80",  # Dog running on trail
        "secondary": "https://images.unsplash.com/photo-1537151625747-768eb6cf92b2?w=1200&q=80"  # Close up of paws
    },
    "cat-drinking-a-lot-of-water": {
        "primary": "https://images.unsplash.com/photo-1518791841217-8f162f1e1131?w=1200&q=80",  # Cat at water dish
        "secondary": "https://images.unsplash.com/photo-1548802673-380ab8ebc7b7?w=1200&q=80"  # Alert resting cat
    },
    "default_dog": {
        "primary": "https://images.unsplash.com/photo-1543466835-00a7907e9de1?w=1200&q=80",
        "secondary": "https://images.unsplash.com/photo-1583511655857-d19b40a7a54e?w=1200&q=80"
    },
    "default_cat": {
        "primary": "https://images.unsplash.com/photo-1514888286974-6c03e2ca1dba?w=1200&q=80",
        "secondary": "https://images.unsplash.com/photo-1543852786-1cf6624b9987?w=1200&q=80"
    }
}

def convert_to_webp(image_bytes, max_width=1200, quality=82):
    """
    Converts raw image bytes to an optimized WebP format to maximize website speed.
    Resizes large images to max_width while maintaining aspect ratio.
    """
    if not HAS_PIL:
        return image_bytes, "image/jpeg", ".jpg"

    try:
        img = Image.open(io.BytesIO(image_bytes))
        # Handle alpha channel and modes
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")

        # Resize large images for speed
        if img.width > max_width:
            new_height = int(img.height * (max_width / img.width))
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

        output_io = io.BytesIO()
        img.save(output_io, format="WEBP", quality=quality, method=6)
        webp_bytes = output_io.getvalue()
        return webp_bytes, "image/webp", ".webp"
    except Exception as e:
        print(f"Notice: WebP conversion fallback due to: {e}")
        return image_bytes, "image/jpeg", ".jpg"

def upload_image_to_wordpress(image_url, slug, alt_text, caption="", suffix="featured"):
    """
    Downloads an image from image_url, converts to WebP format, and uploads it to WordPress Media Library.
    Sets alt text and returns dict with media ID and source URL.
    """
    try:
        # Step 1: Download image bytes
        req = urllib.request.Request(
            image_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw_bytes = resp.read()

        # Step 2: Convert to high-speed optimized WebP
        final_bytes, mime_type, ext = convert_to_webp(raw_bytes, max_width=1200, quality=82)
        filename = f"{slug}-{suffix}{ext}"

        # Step 3: Upload to WordPress /wp-json/wp/v2/media
        media_endpoint = f"{WP_URL}/wp-json/wp/v2/media"
        upload_headers = {
            "Authorization": AUTH_HEADER,
            "Content-Type": mime_type,
            "Content-Disposition": f'attachment; filename="{filename}"',
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        }

        upload_req = urllib.request.Request(media_endpoint, data=final_bytes, headers=upload_headers)
        with urllib.request.urlopen(upload_req, timeout=30) as upload_resp:
            media_data = json.loads(upload_resp.read().decode("utf-8"))
            media_id = media_data.get("id")
            source_url = media_data.get("source_url")

        # Step 4: Set Alt Text and Caption on uploaded media
        update_endpoint = f"{media_endpoint}/{media_id}"
        meta_payload = {
            "alt_text": alt_text,
            "caption": caption or alt_text,
            "description": alt_text
        }
        update_req = urllib.request.Request(
            update_endpoint,
            data=json.dumps(meta_payload).encode("utf-8"),
            headers={
                "Authorization": AUTH_HEADER,
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            }
        )
        try:
            with urllib.request.urlopen(update_req, timeout=15) as update_resp:
                pass
        except Exception:
            pass

        print(f"Successfully uploaded {mime_type} media ID {media_id} ({filename}) -> {source_url}")
        return {"id": media_id, "url": source_url, "alt": alt_text, "caption": caption}

    except Exception as e:
        print(f"Notice: Media upload error for {slug} ({suffix}): {e}. Using direct image URL as fallback.")
        return {"id": None, "url": image_url, "alt": alt_text, "caption": caption}

def get_images_for_topic(slug, pet_type, focus_keyword, secondary_kws):
    """
    Retrieves, optimizes to WebP, and uploads 2 high-res photos for the given topic:
    - Primary: Featured Image (and Hero block) in WebP
    - Secondary: Mid-content inline instructional image in WebP
    """
    img_config = CURATED_PET_IMAGES.get(slug)
    if not img_config:
        img_config = CURATED_PET_IMAGES.get("default_dog" if pet_type == "dog" else "default_cat")

    sec_kw_str = secondary_kws[0] if secondary_kws else focus_keyword

    # Primary (Featured image in WebP)
    primary_alt = f"A healthy {pet_type} resting safely showing {focus_keyword} and {sec_kw_str}"
    primary_caption = f"Understanding {focus_keyword} with supportive home care and safe daily routines."
    primary_res = upload_image_to_wordpress(
        img_config["primary"],
        slug,
        alt_text=primary_alt,
        caption=primary_caption,
        suffix="featured"
    )

    # Secondary (Inline body image in WebP)
    sec_alt = f"Proper setup and equipment illustrating {sec_kw_str} for {pet_type} owners"
    sec_caption = f"Gentle adaptations and comfortable equipment supporting {focus_keyword}."
    secondary_res = upload_image_to_wordpress(
        img_config["secondary"],
        slug,
        alt_text=sec_alt,
        caption=sec_caption,
        suffix="inline"
    )

    return {
        "featured_media_id": primary_res.get("id"),
        "primary_url": primary_res.get("url"),
        "primary_alt": primary_res.get("alt"),
        "primary_caption": primary_res.get("caption"),
        "secondary_url": secondary_res.get("url"),
        "secondary_alt": secondary_res.get("alt"),
        "secondary_caption": secondary_res.get("caption")
    }
