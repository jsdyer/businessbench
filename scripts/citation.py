"""Render a local, readable citation with an optional clipboard shortcut."""
from html import escape


def citation(content, label="result", *, key=""):
    citation_id = f' id="{escape(key, quote=True)}"' if key else ""
    return (
        f'<div class="citation" data-citation{citation_id}>'
        f'<button type="button" hidden aria-label="Copy {escape(label, quote=True)} citation">Copy citation</button>'
        '<span role="status"></span><details><summary>Read citation</summary>'
        f'<p data-citation-text>{content}</p></details></div>'
    )
