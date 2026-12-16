"""Homepage auto-updater with live interactive tool search bar & clean dark responsive theme.

Scans all tool pages in output/pages/ and regenerates index.html
to list every tool with real-time client-side search.
"""

import re
from pathlib import Path
from datetime import datetime
import sys
from jinja2 import Environment, FileSystemLoader

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import PAGES_DIR, SITE_NAME, SITE_URL, TEMPLATES_DIR


def extract_tool_info(filepath: Path) -> dict:
    """Extract tool name, description, and category from an HTML page."""
    content = filepath.read_text(encoding="utf-8")
    slug = filepath.stem
    
    title_match = re.search(r"<h1[^>]*>(.*?)</h1>", content, re.DOTALL)
    tool_name = re.sub(r"<[^>]+>", "", title_match.group(1).strip()) if title_match else slug.replace("-", " ").title()
    
    desc_match = re.search(r'<meta\s+name="description"\s+content="(.*?)"', content)
    description = desc_match.group(1).strip()[:110] if desc_match else ""
    if len(description) == 110:
        description += "..."
    
    category = "Developer Tools"
    if "pdf" in slug:
        category = "PDF Tools"
    elif any(word in slug for word in ["meta", "robots", "sitemap", "seo", "schema", "slug"]) and "json-schema" not in slug:
        category = "SEO Tools"
    elif any(word in slug for word in ["token", "prompt", "llm", "ai", "cost", "embedding"]):
        category = "AI Utilities"
    elif any(word in slug for word in ["color", "gradient", "favicon", "image", "svg", "css", "px", "rem", "rgb", "hsl", "hex", "exif", "palette", "filter", "blur", "recorder", "screen", "voice"]):
        category = "Design Tools"
    elif any(word in slug for word in ["word", "case", "lorem", "text", "counter", "markdown", "repeater", "line"]):
        category = "Text Tools"

    # Build plain-English / intent search aliases
    intent_aliases = []
    if "pdf" in slug:
        intent_aliases.extend(["pdf", "document", "shrink", "combine", "extract", "rotate", "delete page"])
    if "image" in slug or "favicon" in slug or "svg" in slug or "exif" in slug or "palette" in slug:
        intent_aliases.extend(["photo", "picture", "png", "jpg", "webp", "compress", "shrink", "resize", "icon", "privacy", "gps", "metadata"])
    if "recorder" in slug or "screen" in slug or "voice" in slug:
        intent_aliases.extend(["record", "video", "audio", "mic", "microphone", "capture", "webm", "offline", "no upload"])
    if "json" in slug:
        intent_aliases.extend(["pretty", "beautify", "validate", "lint", "parse", "api", "object"])
    if "jwt" in slug:
        intent_aliases.extend(["token", "auth", "bearer", "decode", "verify", "claims"])
    if "cron" in slug:
        intent_aliases.extend(["schedule", "timer", "job", "interval", "linux", "github actions"])
    if "diff" in slug:
        intent_aliases.extend(["compare", "difference", "merge", "changes"])
    if "password" in slug:
        intent_aliases.extend(["secret", "random", "passphrase", "security"])
    if "hash" in slug:
        intent_aliases.extend(["sha256", "md5", "checksum", "digest", "encrypt"])
    if "robots" in slug or "meta" in slug:
        intent_aliases.extend(["seo", "crawler", "google", "social preview", "block ai"])
    if "token" in slug or "llm" in slug or "embedding" in slug or "prompt" in slug:
        intent_aliases.extend(["openai", "gpt", "claude", "gemini", "chatgpt", "ai pricing", "context"])

    return {
        "slug": slug,
        "name": tool_name,
        "description": description,
        "category": category,
        "tags": " ".join(sorted(set(intent_aliases))),
    }


CATEGORY_ICONS = {
    "PDF Tools": "📄",
    "AI Utilities": "⚡",
    "Developer Tools": "🛠️",
    "Text Tools": "📝",
    "Design Tools": "🎨",
    "SEO Tools": "🔍",
}


def update_homepage() -> str:
    """Regenerate index.html using Jinja2 homepage_template.html."""
    if not PAGES_DIR.exists():
        return "ERROR: output/pages/ directory not found."
    
    html_files = sorted([
        f for f in PAGES_DIR.glob("*.html")
        if f.stem not in ("index", "404", "privacy", "terms", "about", "contact", "admin-ignore")
    ])
    
    if not html_files:
        return "ERROR: No tool pages found."
    
    tools_by_category = {}
    for f in html_files:
        info = extract_tool_info(f)
        cat = info["category"]
        if cat not in tools_by_category:
            tools_by_category[cat] = []
        tools_by_category[cat].append(info)
    
    category_order = ["PDF Tools", "AI Utilities", "Developer Tools", "Design Tools", "Text Tools", "SEO Tools"]
    categories = []
    for cat in category_order:
        if cat not in tools_by_category:
            continue
        categories.append({
            "name": cat,
            "slug": cat.lower().replace(" ", "-"),
            "icon": CATEGORY_ICONS.get(cat, "🔧"),
            "tools": tools_by_category[cat]
        })
    
    total_tools = len(html_files)
    
    # Locate templates directory robustly
    templates_dir = TEMPLATES_DIR
    if not (templates_dir / "homepage_template.html").exists():
        if (PAGES_DIR / "templates" / "homepage_template.html").exists():
            templates_dir = PAGES_DIR / "templates"
        elif (PROJECT_ROOT / "templates" / "homepage_template.html").exists():
            templates_dir = PROJECT_ROOT / "templates"
            
    env = Environment(loader=FileSystemLoader(str(templates_dir)))
    template = env.get_template("homepage_template.html")
    homepage_html = template.render(
        site_name=SITE_NAME,
        site_url=SITE_URL,
        total_tools=total_tools,
        year=datetime.now().year,
        categories=categories
    )
    
    index_path = PAGES_DIR / "index.html"
    index_path.write_text(homepage_html, encoding="utf-8")
    
    return f"SUCCESS: Homepage updated with Jinja2 template and {total_tools} tools across {len(categories)} categories."


if __name__ == "__main__":
    result = update_homepage()
    print(result)
