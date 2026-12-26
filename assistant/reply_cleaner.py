"""Cleans a reply before the visitor sees it.

Rules (from REQUIREMENTS.md):
  - A reply may link only to ibm.com pages. Every other link is removed.
  - Every image is removed, even one hosted on ibm.com.

Only the parsed destination of a link decides whether it stays. The text a
link shows is never trusted. Allowed: http or https, the host ibm.com or any
subdomain of it, port 80 or 443 (or none), no user-info before the host, and
a path that is not an image file. Anything that cannot be parsed is removed.
"""

import html
import re
from urllib.parse import urlsplit

LINK_REMOVED = "[link removed]"
IMAGE_REMOVED = "[image removed]"

_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".ico", ".tif", ".tiff", ".avif")
_ALLOWED_PORTS = (None, 80, 443)

# Images: Markdown (inline and reference style) and HTML tags.
_MD_IMAGE = re.compile(r"!\[[^\]]*\]\s*(?:\([^)]*\)|\[[^\]]*\])")
_HTML_IMAGE = re.compile(r"<\s*(?:img|image|picture|source|svg)\b[^>]*>", re.IGNORECASE)

# Links: HTML anchors, Markdown inline links, Markdown reference links and definitions.
_HTML_ANCHOR = re.compile(r"<\s*a\b([^>]*)>(.*?)<\s*/\s*a\s*>", re.IGNORECASE | re.DOTALL)
_HTML_ANCHOR_TAG = re.compile(r"<\s*/?\s*a\b[^>]*>", re.IGNORECASE)
_HREF = re.compile(r"""href\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)
_MD_LINK = re.compile(r"\[([^\]]*)\]\(\s*<?([^)\s>]*)>?[^)]*\)")
_MD_REFERENCE_LINK = re.compile(r"\[([^\]]+)\]\s*\[[^\]]*\]")
_MD_REFERENCE_DEFINITION = re.compile(r"^[ \t]*\[[^\]]+\]:[ \t]*\S.*$", re.MULTILINE)

# A web address anywhere in the text: with a scheme, protocol-relative (//host),
# or starting with www. Other schemes that run code or carry data are included
# so that they are removed too.
_BARE_URL = re.compile(
    r"""(?:\b(?:https?|ftps?|file|javascript|data|vbscript):[/\\]*|(?<![:\w])[/\\]{2})[^\s<>"'`()\[\]]+"""
    r"""|\bwww\.[^\s<>"'`()\[\]]+""",
    re.IGNORECASE,
)


def is_allowed_url(url):
    """True only for an http(s) address on ibm.com or a subdomain, and not an image."""
    url = url.strip().replace("\\", "/")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in url):
        return False
    if url.lower().startswith("www."):
        url = "//" + url
    scheme = re.match(r"(?i)(https?):/*", url)
    if scheme:
        url = scheme.group(1).lower() + "://" + url[scheme.end():]
    elif not url.startswith("//"):
        return False
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port
    except ValueError:
        return False
    if not host or "@" in parts.netloc or port not in _ALLOWED_PORTS:
        return False
    if not re.fullmatch(r"[a-z0-9.-]+", host):
        return False
    if not (host == "ibm.com" or host.endswith(".ibm.com")):
        return False
    return not parts.path.lower().endswith(_IMAGE_EXTENSIONS)


def _unescape(text):
    """Undo HTML escaping, so an address cannot hide as &#58;// or &amp;."""
    for _ in range(3):
        unescaped = html.unescape(text)
        if unescaped == text:
            break
        text = unescaped
    return text


def _anchor(match):
    href = _HREF.search(match.group(1))
    url = next((group for group in href.groups() if group), "") if href else ""
    inner = match.group(2)
    return f"{inner} ({url.strip()})" if is_allowed_url(url) else inner


def _markdown_link(match):
    return match.group(0) if is_allowed_url(match.group(2)) else match.group(1)


def _bare_url(match):
    return match.group(0) if is_allowed_url(match.group(0)) else LINK_REMOVED


def clean_reply(text):
    """Return the reply with images and every non-ibm.com link removed."""
    text = _unescape(text)
    text = _MD_IMAGE.sub(IMAGE_REMOVED, text)
    text = _HTML_IMAGE.sub(IMAGE_REMOVED, text)
    text = _HTML_ANCHOR.sub(_anchor, text)
    text = _HTML_ANCHOR_TAG.sub("", text)
    text = _MD_LINK.sub(_markdown_link, text)
    text = _MD_REFERENCE_DEFINITION.sub("", text)
    text = _MD_REFERENCE_LINK.sub(lambda match: match.group(1), text)
    return _BARE_URL.sub(_bare_url, text)
