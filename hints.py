"""Clues. Every clue is a written hint stored in the database (no AI, no internet, no cost)."""
import re

MAX_WORDS = 25          # a clue must be UNDER 25 words

# Words an older learner may not know. Written hints must not use them.
TECHNICAL_WORDS = {
    "icon", "interface", "ui", "menu bar", "navigate", "navigation", "toggle",
    "swipe", "cursor", "click", "url", "browser", "settings menu", "tab bar",
    "app drawer", "widget", "gesture", "attachment", "pdf", "notification",
    "toolbar", "dropdown", "hyperlink", "scroll bar",
}

FALLBACK_CLUE = "Read the instruction again and look carefully at the phone screen."


def word_count(text):
    return len(text.split())


def is_good_clue(text):
    """Rules from the brief: not empty, under 25 words, no technical words."""
    if not text or not text.strip():
        return False
    if word_count(text) >= MAX_WORDS:
        return False
    lowered = text.lower()
    return not any(re.search(r"\b" + re.escape(w) + r"\b", lowered) for w in TECHNICAL_WORDS)


def get_clue(step):
    """Returns the written clue for this step. Never fails: falls back to a general clue."""
    try:
        clue = (step["hint"] or "").strip()
    except (KeyError, IndexError, TypeError):
        clue = ""
    return clue if is_good_clue(clue) else FALLBACK_CLUE
