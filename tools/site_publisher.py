"""Tool page generation and publishing module."""

import json
import re
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from config.settings import PAGES_DIR, SITE_NAME, TEMPLATES_DIR, QUEUE_PATH, SITE_URL


RELATED_SLUG_ALIASES = {
    "diff-checker": "diff-checker-and-text-compare",
    "unix-timestamp-converter": "timestamp-converter",
    "tailwind-css-color-palette-generator": "tailwind-color-palette-generator",
    "tailwind-css-palette-generator": "tailwind-color-palette-generator",
    "tailwind-color-palette": "tailwind-color-palette-generator",
    "sql-formatter": "sql-formatter-and-beautifier",
    "sql-formatter-beautifier": "sql-formatter-and-beautifier",
    "json-to-typescript-interface-generator": "json-to-typescript-generator",
    "json-to-typescript-interface": "json-to-typescript-generator",
    "json-to-typescript-interfaces": "json-to-typescript-generator",
    "svg-optimizer": "svg-optimizer-and-viewer",
    "env-to-json-environment-converter": "env-to-json-converter",
    "ai-prompt-token-counter": "ai-prompt-token-estimator",
    "ascii-to-binary-converter": "ascii-binary-converter",
    "base64-string-encoder": "base64-encoder",
    "css-grid-layout-generator": "css-grid-generator",
    "csv-to-markdown-table": "csv-to-markdown-table-converter",
    "curl-to-javascript-fetch-converter": "curl-to-fetch-converter",
    "dns-lookup-tool": "subdomain-finder-and-dns-lookup",
    "dns-record-lookup": "subdomain-finder-and-dns-lookup",
    "favicon-generator": "svg-to-png-converter",
    "hex-to-rgb-and-hsl-color-converter": "hex-to-rgb-converter",
    "html-entity-encoder-decoder": "html-entity-encoder",
    "image-to-base64-data-uri-converter": "base64-image-encoder",
    "json-formatter-validator": "json-formatter",
    "json-to-go-struct-converter": "json-to-go-struct",
    "json-to-rust-struct-converter": "json-to-rust-struct",
    "json-to-yaml-data-converter": "json-to-yaml-converter",
    "jwt-decoder": "jwt-decoder-and-debugger",
    "llm-context-calculator": "llm-context-window-calculator",
    "markdown-live-previewer": "markdown-previewer",
    "markdown-table-to-json-array-converter": "markdown-table-to-json",
    "openai-structured-outputs-json-schema-generator": "openai-json-schema-generator",
    "regex-cheat-sheet-and-tester": "regex-tester-and-cheat-sheet",
    "regex-tester": "regex-tester-and-cheat-sheet",
    "url-encoder-decoder": "url-encoder",
    "url-encoder-and-decoder": "url-encoder",
    "url-parser-query-extractor": "url-parser-and-query-params",
    "url-parser-query-parameter-extractor": "url-parser-and-query-params",
    "url-parser-query-string-extractor": "url-parser-and-query-params",
    "uuid-v4-generator": "uuid-generator",
    "merge-pdf-files-online": "pdf-merger-online",
    "split-pdf-and-extract-pages": "pdf-splitter-online",
    "images-to-pdf-converter": "image-to-pdf-converter",
    "png-jpg-webp-converter": "image-format-converter",
    "image-resizer-and-cropper": "image-resizer-online",
    "pdf-to-png-jpg": "pdf-to-image-converter",
    "pdf-watermark-tool": "pdf-watermark-and-page-numbers",
    "sign-pdf-online": "pdf-signer-online",
    "exif-metadata-stripper": "exif-privacy-stripper",
    "image-blur-and-filters": "image-filter-and-blur-editor",
    "image-color-palette-extractor": "image-palette-extractor",
    "offline-screen-recorder": "screen-recorder-online",
    "offline-voice-recorder": "voice-recorder-online",
}


def resolve_related_slug(rt_name: str, existing_slugs: set[str]) -> str | None:
    """Resolve a human-readable related tool name to an existing HTML slug."""
    normalized = re.sub(r"[^a-z0-9]+", "-", rt_name.lower()).strip("-")
    if normalized in existing_slugs:
        return normalized
    aliased = RELATED_SLUG_ALIASES.get(normalized)
    if aliased and aliased in existing_slugs:
        return aliased
    tokens = [t for t in normalized.split("-") if len(t) > 1]
    if not tokens:
        return None
    best_slug = None
    best_score = 0
    for candidate in existing_slugs:
        cand_tokens = set(candidate.split("-"))
        overlap = sum(1 for t in tokens if t in cand_tokens)
        if overlap == len(tokens) and overlap > best_score:
            best_score = overlap
            best_slug = candidate
    return best_slug

def build_tool_page(keyword: str, tool_name: str, description: str, category: str, faq_items: str, related_tools: str = "", tool_type: str = "") -> str:
    """
    Builds a tool page using a Jinja2 template and saves it to output/pages/.
    """
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    slug = keyword.lower().replace(" ", "-")
    output_path = PAGES_DIR / f"{slug}.html"
    
    faq_list = []
    if faq_items:
        pairs = faq_items.split("|||")
        for pair in pairs:
            if ":::" in pair:
                q, a = pair.split(":::", 1)
                faq_list.append({"question": q.strip(), "answer": a.strip()})
                
    related_list = [rt.strip() for rt in related_tools.split(",")] if related_tools else []
    
    try:
        env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)))
        template = env.get_template("tool_page_template.html")
    except Exception as e:
        # Fallback if template doesn't exist yet
        return f"Error loading template: {str(e)}. Ensure templates/tool_page_template.html exists."
    if len(tool_name) <= 24:
        meta_title = f"{tool_name} – Fast, Free & Online | {SITE_NAME}"
    elif len(tool_name) <= 36:
        meta_title = f"{tool_name} – Free Online Tool | {SITE_NAME}"
    elif len(tool_name) <= 44:
        meta_title = f"{tool_name} – Free & Online | {SITE_NAME}"
    else:
        meta_title = f"{tool_name} | {SITE_NAME}"
    page_slug = slug
    page_url = f"{SITE_URL}/{slug}.html"
    category_slug = category.lower().replace(" ", "-").replace("&", "and")

    existing_slugs = {
        f.stem for f in PAGES_DIR.glob("*.html")
        if f.stem not in ("index", "404", "privacy", "terms", "about", "contact", "admin-ignore", "pdf-tools", "ai-utilities", "developer-tools", "design-tools", "text-tools", "seo-tools")
    }
    related_tool_list = []
    seen_related = set()
    for rt in related_list:
        rt_slug = resolve_related_slug(rt, existing_slugs)
        if rt_slug and rt_slug != slug and rt_slug not in seen_related:
            seen_related.add(rt_slug)
            related_tool_list.append({"name": rt, "slug": rt_slug})

    # Load the correct widget HTML based on tool_type
    widget_html = ""
    widgets_dir = Path("widgets")
    if not widgets_dir.exists() and (PAGES_DIR / "widgets").exists():
        widgets_dir = PAGES_DIR / "widgets"
    elif not widgets_dir.exists() and (PAGES_DIR.parent.parent / "widgets").exists():
        widgets_dir = PAGES_DIR.parent.parent / "widgets"
    widget_map_path = widgets_dir / "widget_map.json"

    if tool_type:
        # Try to find widget by tool_type
        slug_type = tool_type.lower().replace(" ", "-")
        
        # Check widget_map.json first
        if widget_map_path.exists():
            try:
                widget_map = json.loads(widget_map_path.read_text())
                widget_file = widget_map.get(slug_type, "")
                if widget_file:
                    widget_path = widgets_dir / widget_file
                    if widget_path.exists():
                        widget_html = widget_path.read_text(encoding="utf-8")
            except (json.JSONDecodeError, FileNotFoundError):
                pass
        
        # Fallback: try direct filename match
        if not widget_html:
            direct_path = widgets_dir / f"{slug_type}.html"
            if direct_path.exists():
                widget_html = direct_path.read_text(encoding="utf-8")

    # If no specific widget found, use universal interactive converter widget
    if not widget_html:
        univ_path = widgets_dir / "universal-converter.html"
        if univ_path.exists():
            widget_html = univ_path.read_text(encoding="utf-8")
        else:
            widget_html = '<div class="tool-container"><div class="tool-surface"><h3>Interactive Utility</h3><textarea id="tool-in" placeholder="Enter input text or data here..."></textarea><button onclick="alert(\'Processed!\')">Run Utility</button></div></div>'

    from datetime import datetime
    html_content = template.render(
        tool_name=tool_name,
        description=description,
        category=category,
        category_name=category,
        category_slug=category_slug,
        faq_items=faq_list,
        related_tools=related_tool_list,
        meta_title=meta_title,
        meta_description=description,
        page_url=page_url,
        site_url=SITE_URL,
        site_name=SITE_NAME,
        slug=slug,
        year=datetime.now().year,
        widget_html=widget_html,
        tool_widget_html=widget_html,
    )

    output_path.write_text(html_content, encoding="utf-8")
    return f"SUCCESS: Page created at {output_path} | URL: {page_url}"

def check_existing_tool(keyword: str) -> str:
    """
    Checks if a page already exists for this keyword.
    """
    slug = keyword.lower().replace(" ", "-")
    output_path = PAGES_DIR / f"{slug}.html"
    
    if output_path.exists():
        return f"EXISTS: {output_path}"
        
    if QUEUE_PATH.exists():
        try:
            queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
            for item in queue:
                if item.get("keyword") == keyword and item.get("status") == "published":
                    return f"EXISTS_IN_QUEUE: {keyword} is marked published."
        except json.JSONDecodeError:
            pass
            
    return "NOT_FOUND"

def mark_tool_published(keyword: str, url: str) -> str:
    """
    Updates tool_queue.json setting status to published.
    """
    import datetime
    
    if not QUEUE_PATH.exists():
        QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
        QUEUE_PATH.write_text("[]", encoding="utf-8")
        
    try:
        queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        queue = []
        
    updated = False
    for item in queue:
        if item.get("keyword") == keyword:
            item["status"] = "published"
            item["published_date"] = datetime.datetime.now().isoformat()
            item["url"] = url
            updated = True
            break
            
    if not updated:
        queue.append({
            "keyword": keyword,
            "status": "published",
            "published_date": datetime.datetime.now().isoformat(),
            "url": url
        })
        
    QUEUE_PATH.write_text(json.dumps(queue, indent=2), encoding="utf-8")
    return f"Successfully marked '{keyword}' as published."

def get_next_pending_tool() -> str:
    """
    Returns the first item with status 'pending' from the tool queue.
    """
    if not QUEUE_PATH.exists():
        return "QUEUE_EMPTY"
        
    try:
        queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
        for item in queue:
            if item.get("status") == "pending":
                return json.dumps(item, indent=2)
    except json.JSONDecodeError:
        pass
        
    return "QUEUE_EMPTY"
