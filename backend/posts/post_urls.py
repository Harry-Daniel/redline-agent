"""The one place a LinkedIn post URL is validated and put in canonical form.

Everything that validates, compares or stores Post.post_url goes through
normalize_post_url, so two links to the same post (one with tracking
parameters, one with a trailing slash) compare equal and the unique
constraint on post_url catches them.
"""
from urllib.parse import urlsplit, urlunsplit

# Mirrors Post.post_url's max_length. Kept here (not read from the model) so
# this module has no model import and models.py can import it.
POST_URL_MAX_LENGTH = 500


def normalize_post_url(url):
    """Returns the canonical form of a LinkedIn URL, or raises ValueError.

    Strips whitespace, requires https, lowercases the host, drops the query
    string, fragment, any credentials or default port, and trailing slashes.
    Rejects any host that isn't linkedin.com or a subdomain of it.
    """
    if not isinstance(url, str) or not url.strip():
        raise ValueError("A 'url' to the post on LinkedIn is required.")
    url = url.strip()
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        port = parts.port  # raises ValueError for a malformed port
    except ValueError:
        raise ValueError("url is not a valid URL.") from None
    if parts.scheme != "https":
        raise ValueError("url must start with https://.")
    if host != "linkedin.com" and not host.endswith(".linkedin.com"):
        raise ValueError("url must point to linkedin.com.")
    if parts.username is not None or parts.password is not None:
        raise ValueError("url must not contain a username or password.")
    if port not in (None, 443):
        raise ValueError("url must not use a non-standard port.")

    normalized = urlunsplit(("https", host, parts.path.rstrip("/"), "", ""))
    if len(normalized) > POST_URL_MAX_LENGTH:
        raise ValueError(f"url must be at most {POST_URL_MAX_LENGTH} characters.")
    return normalized
