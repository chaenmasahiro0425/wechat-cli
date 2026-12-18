"""Compatibility imports for the original wxtrip filters."""

from chat_filters import has_clock, matches_topic, normalize

TOPICS = ("time", "place", "ride", "change")
__all__ = ["TOPICS", "has_clock", "matches_topic", "normalize"]
