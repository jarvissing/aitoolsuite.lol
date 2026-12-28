"""Rebuild all existing tool HTML pages using the updated tool_page_template.html.

Preserves every tool's exact interactive widget, metadata, FAQs, and related links.
Usage:
    python tools/rebuild_all_pages.py
"""

import json
import re
import sys
from pathlib import Path
from datetime import datetime
from jinja2 import Environment, FileSystemLoader

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import PAGES_DIR, SITE_NAME, SITE_URL, TEMPLATES_DIR
from tools.homepage_updater import update_homepage, NON_TOOL_STEMS, extract_tool_info
from tools.sitemap_generator import generate_sitemap
from tools.qa_checker import run_full_qa


def strip_scripts(html_fragment: str) -> str:
    return re.sub(r"<script\b[^>]*>[\s\S]*?</script>", "", html_fragment, flags=re.IGNORECASE)


def extract_widget_html(content: str) -> str:
    start_m = re.search(r'<div\s+class="tool-surface"\s*>', content)
    if not start_m:
        return ""
    rest = content[start_m.end():]
    end_m = re.search(
        r'\n\s*(?:<!--\s*(?:FAQ Section|Recommended Developer|Related Tools)|<section\s+class="(?:affiliate-section|faq-section|related-section)"|<footer>)',
        rest,
    )
    chunk = rest[:end_m.start()] if end_m else rest
    # Strip trailing closing </div> for .tool-surface plus any legacy orphan </div>/<!-- FAQ Section -->
    chunk = re.sub(r'(?:\s*<!--\s*FAQ Section\s*-->\s*|\s*</div>\s*)+$', "", chunk.rstrip())
    # Re-balance if chunk ends with an extra unmatched </div> outside scripts
    no_scripts = strip_scripts(chunk)
    opens = len(re.findall(r"<div\b", no_scripts, re.IGNORECASE))
    closes = len(re.findall(r"</div>", no_scripts, re.IGNORECASE))
    while closes > opens and chunk.rstrip().endswith("</div>"):
        chunk = re.sub(r"\s*</div>\s*$", "", chunk.rstrip())
        no_scripts = strip_scripts(chunk)
        opens = len(re.findall(r"<div\b", no_scripts, re.IGNORECASE))
        closes = len(re.findall(r"</div>", no_scripts, re.IGNORECASE))
    return chunk.strip()


def extract_json_ld_block(content: str, schema_type: str) -> dict | None:
    for m in re.finditer(r'<script\s+type="application/ld\+json"\s*>([\s\S]*?)</script>', content):
        raw = m.group(1).strip()
        try:
            data = json.loads(raw)
            if isinstance(data, dict) and data.get("@type") == schema_type:
                return data
        except Exception:
            continue
    return None


def rebuild_all() -> None:
    templates_dir = TEMPLATES_DIR
    if not (templates_dir / "tool_page_template.html").exists():
        templates_dir = PAGES_DIR / "templates"
    env = Environment(loader=FileSystemLoader(str(templates_dir)))
    template = env.get_template("tool_page_template.html")

    html_files = sorted([
        f for f in PAGES_DIR.glob("*.html")
        if f.stem not in NON_TOOL_STEMS
    ])

    rebuilt = 0
    skipped = []
    for filepath in html_files:
        content = filepath.read_text(encoding="utf-8")
        slug = filepath.stem
        info = extract_tool_info(filepath)

        widget_html = extract_widget_html(content)
        if not widget_html:
            skipped.append(slug)
            continue

        title_m = re.search(r"<title>([\s\S]*?)</title>", content)
        meta_title = title_m.group(1).strip() if title_m else f"{info['name']} | {SITE_NAME}"

        desc_m = re.search(r'<meta\s+name="description"\s+content="(.*?)"', content, re.DOTALL)
        full_desc = desc_m.group(1).strip() if desc_m else info["description"]

        cat_m = re.search(r'<div\s+class="tool-badge">(.*?)</div>', content, re.DOTALL) or re.search(
            r'class="tool-badge"[^>]*>(.*?)</a>', content, re.DOTALL
        )
        canonical_cats = {"Developer Tools", "Design Tools", "Text Tools", "PDF Tools", "AI Utilities", "SEO Tools"}
        raw_cat = re.sub(r"<[^>]+>", "", cat_m.group(1)).strip() if cat_m else info["category"]
        category_name = raw_cat if raw_cat in canonical_cats else info["category"]
        category_slug = category_name.lower().replace(" ", "-").replace("&", "and")

        # Extract FAQs cleanly from JSON-LD or HTML
        faq_items = []
        faq_ld = extract_json_ld_block(content, "FAQPage")
        if faq_ld and isinstance(faq_ld.get("mainEntity"), list):
            for q in faq_ld["mainEntity"]:
                if isinstance(q, dict) and q.get("name"):
                    ans = q.get("acceptedAnswer", {}).get("text", "")
                    faq_items.append({"question": q["name"], "answer": ans})
        if not faq_items:
            for fm in re.finditer(
                r'<h3[^>]*class="faq-question"[^>]*>(.*?)</h3>\s*<p[^>]*class="faq-answer"[^>]*>(.*?)</p>',
                content,
                re.DOTALL,
            ):
                faq_items.append({"question": fm.group(1).strip(), "answer": fm.group(2).strip()})
        if len(faq_items) < 3:
            defaults = [
                {
                    "question": f"Does {info['name']} upload my data to any server?",
                    "answer": "No. All processing happens strictly inside your browser memory with zero network uploads.",
                },
                {
                    "question": f"Is {info['name']} free without sign-up?",
                    "answer": "Yes. You can run unlimited conversions locally with no accounts, limits, or watermarks.",
                },
                {
                    "question": "Can I use it alongside another tool?",
                    "answer": "Yes. Click Split Screen in the top bar to open a second utility side-by-side in the same tab.",
                },
            ]
            seen_q = {f["question"] for f in faq_items}
            for d in defaults:
                if len(faq_items) >= 3:
                    break
                if d["question"] not in seen_q:
                    faq_items.append(d)

        # Extract related tools
        related_tools = []
        rel_sec = re.search(r'<section\s+class="related-section">([\s\S]*?)</section>', content)
        if rel_sec:
            for rm in re.finditer(r'href="/([a-z0-9-]+)\.html"[^>]*>([\s\S]*?)</a>', rel_sec.group(1)):
                r_slug = rm.group(1).strip()
                r_name = re.sub(r"<[^>]+>", "", rm.group(2)).replace("→", "").replace("&rarr;", "").strip()
                if r_slug and (PAGES_DIR / f"{r_slug}.html").exists():
                    related_tools.append({"slug": r_slug, "name": r_name})

        rendered = template.render(
            tool_name=info["name"],
            description=full_desc,
            category=category_name,
            category_name=category_name,
            category_slug=category_slug,
            faq_items=faq_items,
            related_tools=related_tools,
            meta_title=meta_title,
            meta_description=full_desc,
            page_url=f"{SITE_URL}/{slug}.html",
            site_url=SITE_URL,
            site_name=SITE_NAME,
            slug=slug,
            year=datetime.now().year,
            widget_html=widget_html,
            tool_widget_html=widget_html,
        )
        filepath.write_text(rendered, encoding="utf-8")
        rebuilt += 1

    print(f"Rebuilt {rebuilt} tool pages. Skipped: {skipped}")
    print(update_homepage())
    print(generate_sitemap())
    qa = run_full_qa()
    print(qa)


if __name__ == "__main__":
    rebuild_all()
