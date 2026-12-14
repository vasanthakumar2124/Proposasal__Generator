"""SVG sanitization for preview HTML.

Strips script elements, event handler attributes, and javascript: URIs
from SVG strings before inserting them into HTML that will be served
to browsers. Internal diagram SVGs are normally safe, but preview
endpoints must defend against XSS since the content may be user-edited.
"""
from __future__ import annotations

import re

# Attributes that execute JavaScript
_EVENT_HANDLER_RE = re.compile(r"\bon\w+\s*=", re.IGNORECASE)
_JAVASCRIPT_URI_RE = re.compile(r"""javascript:""", re.IGNORECASE)
_SCRIPT_TAG_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)
_SCRIPT_OPEN_RE = re.compile(r"<script\b[^>]*>", re.IGNORECASE)
_FOREIGN_OBJECT_RE = re.compile(r"<foreignObject\b[^>]*>.*?</foreignObject>", re.IGNORECASE | re.DOTALL)


def sanitize_svg(raw_svg: str) -> str:
    """Remove dangerous elements/attributes from an SVG string.

    - <script>...</script> tags
    - <foreignObject>...</foreignObject> (can embed arbitrary HTML)
    - on* event handler attributes (onclick, onload, etc.)
    - javascript: URIs in href/xlink:href attributes

    All other SVG content (shapes, gradients, text, defs, etc.) is
    preserved so diagram rendering stays faithful.
    """
    if not raw_svg or "<svg" not in raw_svg.lower():
        return raw_svg

    cleaned = _SCRIPT_TAG_RE.sub("", raw_svg)
    cleaned = _FOREIGN_OBJECT_RE.sub("", cleaned)
    cleaned = _EVENT_HANDLER_RE.sub("", cleaned)
    cleaned = _JAVASCRIPT_URI_RE.sub('data:text/plain,', cleaned)

    return cleaned


def sanitize_proposal_content(sections: dict) -> dict:
    """Return a copy of *sections* with all SVG payloads sanitized.

    Only keys that contain SVG (<svg...) are touched; everything
    else is passed through unchanged (identity copy).
    """
    out = {}
    for key, value in sections.items():
        if isinstance(value, str) and "<svg" in value.lower():
            out[key] = sanitize_svg(value)
        elif isinstance(value, dict):
            sanitized = {}
            for k, v in value.items():
                if isinstance(v, str) and "<svg" in v.lower():
                    sanitized[k] = sanitize_svg(v)
                else:
                    sanitized[k] = v
            out[key] = sanitized
        else:
            out[key] = value
    return out
