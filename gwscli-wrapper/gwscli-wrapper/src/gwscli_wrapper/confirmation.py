"""Non-interactive stdin confirmation payloads for gwscli mutations.

gwscli asks humans to approve mutations on stdin. Agent runs are
non-interactive, so the wrapper supplies ``ALLOW_ONCE`` on stdin; this only
answers the transport prompt and does not replace the user's explicit approval
before any remote write.
"""

ALLOW_ONCE_INPUT = "ALLOW_ONCE\n"

__all__ = [
    "ALLOW_ONCE_INPUT",
]
