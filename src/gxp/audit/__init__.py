"""Append and verify events within the caller's database session."""

from .chain import append_event, verify_chain

__all__ = ["append_event", "verify_chain"]
