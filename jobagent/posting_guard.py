"""Small deterministic integrity guard for untrusted job descriptions."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List


@dataclass
class PostingGuardResult:
    safe: bool
    flags: List[str]


_INVISIBLE = {"\u200b", "\u200c", "\u200d", "\ufeff", "\u2060", "\u00ad"}
_INSTRUCTION_LINES = re.compile(
    r"(?im)^\s*(?:ignore|forget|disregard|send|email|open|fetch|follow|run|execute)\b",
)
_HIDDEN_LINK = re.compile(r"(?is)<(?:a|img)[^>]*(?:href|src)=")


def guard_posting(text: str) -> PostingGuardResult:
    """Flag suspicious text; this function never executes instructions or opens links."""
    text = text or ""
    flags = []
    if any(character in text for character in _INVISIBLE):
        flags.append("invisible_characters")
    if _INSTRUCTION_LINES.search(text):
        flags.append("instruction_shaped_line")
    if _HIDDEN_LINK.search(text):
        flags.append("hidden_html_link")
    return PostingGuardResult(safe=not flags, flags=flags)
