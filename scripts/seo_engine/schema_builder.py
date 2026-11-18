"""
schema_builder.py
Part of claude-seo integration for Pets & Purpose blog automation.
Generates validated Schema.org JSON-LD markup for:
1. Article / BlogPosting
2. FAQPage (auto-extracted from H3 FAQ headings and subsequent paragraphs)
"""

import re
import json

def extract_faqs_from_html(html_content):
    """
    Extracts Q&A pairs from HTML blocks under FAQ headings.
    Matches <h3 id="faq-...">Question?</h3> followed by paragraph answer.
    """
    faqs = []
    # Pattern to match H3 headings with faq in ID or text, followed by content
    pattern = r'<h3[^>]*id=["\'][^"\']*faq[^"\']*["\'][^>]*>(.*?)</h3>\s*(?:<!--.*?-->\s*)*<p>(.*?)</p>'
    matches = re.findall(pattern, html_content, re.DOTALL | re.IGNORECASE)

    if not matches:
        # Fallback pattern for any H3 ending with '?' followed by paragraph
        fallback_pattern = r'<h3[^>]*>(.*?\?)</h3>\s*(?:<!--.*?-->\s*)*<p>(.*?)</p>'
        matches = re.findall(fallback_pattern, html_content, re.DOTALL | re.IGNORECASE)

    for q, a in matches:
        # Strip internal tags
        clean_q = re.sub(r'<[^>]+>', '', q).strip()
        clean_a = re.sub(r'<[^>]+>', '', a).strip()
        if clean_q and clean_a:
            faqs.append({
                "@type": "Question",
                "name": clean_q,
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": clean_a
                }
            })
    return faqs

def build_schema_json_ld(post_data, primary_image_url=""):
    """
    Constructs a dual-entity Schema.org JSON-LD graph combining Article and FAQPage.
    Returns valid formatted JSON string.
    """
    post_url = f"https://petsandpurpose.net/{post_data['slug']}/"
    faqs = extract_faqs_from_html(post_data.get("content", ""))

    schema_graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "BlogPosting",
                "@id": f"{post_url}#article",
                "isPartOf": {
                    "@type": "WebSite",
                    "@id": "https://petsandpurpose.net/#website",
                    "name": "Pets & Purpose",
                    "url": "https://petsandpurpose.net"
                },
                "headline": post_data["title"],
                "description": post_data["meta_desc"],
                "url": post_url,
                "mainEntityOfPage": post_url,
                "image": primary_image_url or "https://petsandpurpose.net/wp-content/uploads/default-pet.webp",
                "inLanguage": "en-US",
                "author": {
                    "@type": "Organization",
                    "name": "Pets & Purpose Team",
                    "url": "https://petsandpurpose.net"
                },
                "publisher": {
                    "@type": "Organization",
                    "name": "Pets & Purpose",
                    "url": "https://petsandpurpose.net"
                }
            }
        ]
    }

    if faqs:
        schema_graph["@graph"].append({
            "@type": "FAQPage",
            "@id": f"{post_url}#faq",
            "mainEntity": faqs
        })

    return json.dumps(schema_graph, indent=2)

def inject_schema_into_content(content_html, schema_json):
    """Appends Schema.org JSON-LD block inside Gutenberg custom HTML block."""
    schema_block = f"""
<!-- wp:html -->
<script type="application/ld+json">
{schema_json}
</script>
<!-- /wp:html -->
"""
    return content_html + "\n" + schema_block
