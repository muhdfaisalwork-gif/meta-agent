"""Real platform REST API connectors for non-legacy social platforms."""

from python_workers.connectors.social_connectors import dispatch_publish, dispatch_reply

__all__ = ["dispatch_publish", "dispatch_reply"]
