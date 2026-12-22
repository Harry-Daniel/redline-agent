import os

import requests
from django.utils import timezone

from connections.models import PlatformConnection
from .errors import PublishError, PublishUncertain

POSTS_URL = "https://api.linkedin.com/rest/posts"
RESERVED = "\\|{}[]()<>*_~@"
REQUIRED_ENV = ("LINKEDIN_API_VERSION",)


def escape_commentary(text: str) -> str:
    return "".join(f"\\{c}" if c in RESERVED else c for c in text)


def publish_text(text: str) -> str:
    # Everything that can be checked before sending raises PublishError, so the
    # post is marked "failed" (nothing was sent) and never left at "publishing".
    missing = [name for name in REQUIRED_ENV if not os.environ.get(name)]
    if missing:
        raise PublishError(
            f"Server is missing required setting(s): {', '.join(missing)}. Nothing was sent."
        )

    try:
        conn = PlatformConnection.objects.get(platform="linkedin")
    except PlatformConnection.DoesNotExist:
        raise PublishError("LinkedIn isn't connected yet.")

    if not conn.access_token:
        raise PublishError("No LinkedIn token is stored. Reconnect LinkedIn.")

    if not conn.linkedin_member_urn:
        raise PublishError("LinkedIn account ID is missing. Reconnect LinkedIn.")

    if conn.expires_at and conn.expires_at <= timezone.now():
        raise PublishError("LinkedIn token expired. Reconnect LinkedIn.")

    headers = {
        "Authorization": f"Bearer {conn.access_token}",
        "Linkedin-Version": os.environ["LINKEDIN_API_VERSION"],
        "X-Restli-Protocol-Version": "2.0.0",
        "Content-Type": "application/json",
    }
    payload = {
        "author": conn.linkedin_member_urn,
        "commentary": escape_commentary(text),
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }

    # Never retried: LinkedIn has no idempotency key, so anything short of a
    # clear answer is "maybe posted", not "failed". That includes every timeout.
    # Redirects aren't followed: a 307/308 would send the post a second time.
    try:
        res = requests.post(
            POSTS_URL, headers=headers, json=payload, timeout=(5, 30), allow_redirects=False
        )
    except requests.RequestException as e:
        raise PublishUncertain(
            f"Lost contact with LinkedIn ({e.__class__.__name__}). "
            "The post may or may not have gone out."
        )

    if res.status_code == 201:
        return res.headers.get("x-restli-id", "")

    # Only a definite rejection means "not posted". 408 is a timeout, and any
    # other 2xx, a 3xx or a 5xx doesn't say whether the post was created.
    definite_error = 400 <= res.status_code < 500 and res.status_code != 408
    if not definite_error:
        raise PublishUncertain(
            f"LinkedIn returned {res.status_code}. "
            "The post may or may not have gone out."
        )

    raise PublishError(f"LinkedIn returned {res.status_code}: {res.text}")
