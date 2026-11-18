"""
seo_engine package
Adapted from AgriciDaniel/claude-seo for autonomous pet blog generation.
Provides:
- humanize_content: AI pattern cleaning & watermark removal
- audit_quality: Google QRG quality scoring
- build_schema: Schema.org Article + FAQPage JSON-LD generation
"""

from .content_humanize import humanize, strip_invisible
from .content_quality import analyse
from .schema_builder import build_schema_json_ld, inject_schema_into_content

def process_and_audit_seo(content_html, post_data, primary_image_url=""):
    """
    Runs the full claude-seo pre-publish pipeline:
    1. AI humanization & watermark removal
    2. Quality audit (QRG compliance)
    3. Dual Schema.org JSON-LD generation and injection
    Returns dict with updated content, quality score, info density, and schema graph.
    """
    # 1. Humanize content & strip Unicode watermarks
    humanize_res = humanize(content_html)
    cleaned_html = humanize_res.get("cleaned", content_html)
    changes_count = humanize_res.get("change_count", 0)
    invisible_stripped = humanize_res.get("invisible_count", 0)

    # 2. Audit quality against Google QRG
    # Clean tags for pure text analysis
    import re
    clean_text = re.sub(r'<[^>]+>', ' ', cleaned_html)
    clean_text = re.sub(r'\s+', ' ', clean_text).strip()
    quality_res = analyse(clean_text)

    # 3. Generate and inject Schema.org JSON-LD
    schema_json = build_schema_json_ld(post_data, primary_image_url)
    final_html = inject_schema_into_content(cleaned_html, schema_json)

    return {
        "final_content": final_html,
        "overall_quality": quality_res.get("overall_quality", 0),
        "information_density": round(quality_res.get("information_density", 0.0), 3),
        "filler_score": quality_res.get("filler_score", 0),
        "ai_pattern_score": quality_res.get("ai_pattern_score", 0),
        "humanize_changes": changes_count,
        "invisible_stripped": invisible_stripped,
        "schema_json": schema_json
    }
