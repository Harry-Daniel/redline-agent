class PublishError(Exception):
    """The post definitely was not created."""


class PublishUncertain(PublishError):
    """The request may have reached LinkedIn: the post may or may not exist."""


class PublishBlocked(Exception):
    """Refused before sending: the post is posted, in flight, or unconfirmed.

    Deliberately not a PublishError, so it is never mistaken for a failed
    attempt that could be retried.
    """
