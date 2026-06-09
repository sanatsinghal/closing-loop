"""Normalize raw lead input into a structured profile the agent can reason about.

Supports:
  - A LinkedIn URL (we don't scrape — we hand it to the agent as a hint;
    the agent can use the slug as a fallback identifier).
  - Pasted profile text (the common case for the demo — paste the visible
    LinkedIn 'About' / headline / experience block).
  - A file path containing either of the above.

We deliberately keep this dumb. Real extraction happens in the LLM step.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

LINKEDIN_URL_RE = re.compile(
    r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/in/[A-Za-z0-9\-_%]+/?",
    re.IGNORECASE,
)


@dataclass
class LeadInput:
    source_type: str  # "linkedin_url" | "text" | "mixed"
    linkedin_url: str | None
    raw_text: str | None

    def to_prompt_block(self) -> str:
        parts: list[str] = []
        if self.linkedin_url:
            parts.append(f"LinkedIn URL: {self.linkedin_url}")
        if self.raw_text:
            parts.append("Profile text:\n" + self.raw_text.strip())
        if not parts:
            parts.append("(no profile data supplied)")
        return "\n\n".join(parts)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse(raw: str) -> LeadInput:
    """Accept a string that's either a URL, free text, or both mixed together."""
    raw = (raw or "").strip()
    if not raw:
        raise ValueError("Empty lead input")

    url_match = LINKEDIN_URL_RE.search(raw)
    linkedin_url = url_match.group(0).rstrip("/") if url_match else None

    text_only = raw
    if url_match:
        text_only = (raw[: url_match.start()] + raw[url_match.end() :]).strip()
    raw_text = text_only or None

    if linkedin_url and raw_text:
        source_type = "mixed"
    elif linkedin_url:
        source_type = "linkedin_url"
    else:
        source_type = "text"

    return LeadInput(
        source_type=source_type,
        linkedin_url=linkedin_url,
        raw_text=raw_text,
    )


def parse_file(path: str | Path) -> LeadInput:
    return parse(Path(path).read_text(encoding="utf-8"))
