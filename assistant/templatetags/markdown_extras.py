from django import template
from django.utils.safestring import mark_safe

import bleach
import markdown

register = template.Library()


# Allowlist: only tags/attributes actually needed for rendered
# markdown (headings, lists, code blocks, tables, links). Anything
# else -- <script>, <iframe>, onerror=, javascript: links, etc. --
# gets stripped, not just escaped.
ALLOWED_TAGS = [
    "p", "br", "hr",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "strong", "em", "b", "i", "u", "s", "del",
    "ul", "ol", "li",
    "blockquote",
    "code", "pre",
    "a",
    "table", "thead", "tbody", "tr", "th", "td",
    "span", "div",
]

ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "rel", "target"],
    "code": ["class"],
    "pre": ["class"],
    "span": ["class"],
    "div": ["class"],
    "th": ["align"],
    "td": ["align"],
}

ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


@register.filter(name="markdownify")
def markdownify(text):

    if not text:
        return ""

    html = markdown.markdown(
        text,
        extensions=[
            "fenced_code",
            "tables",
            "codehilite",
            "nl2br",
        ]
    )

    # This is the critical step the original filter was missing:
    # mark_safe() on its own does NOT sanitize -- it just tells
    # Django to trust the HTML as-is. Since markdown allows raw
    # HTML to pass through by default, any <script> tag or
    # onerror= attribute present in a message (typed by a user,
    # or coaxed out of the AI model) would previously have been
    # rendered and executed verbatim. bleach.clean() strips
    # anything outside the allowlist before we trust the output.
    clean_html = bleach.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )

    return mark_safe(clean_html)